import json

import pymupdf
import pytest
from fastapi.testclient import TestClient

import ai
import compare
import main
import store
import upload

client = TestClient(main.app)
SAMPLE = json.loads((store.SAMPLES / "revision.json").read_text(encoding="utf-8"))


def fields(side):
    return {c["field"]: {**c[side], "vague": c[side]["value"] is None} for c in SAMPLE["changes"]}


def pdf(*lines):
    document = pymupdf.open()
    document.new_page().insert_text((40, 60), "\n".join(lines), fontsize=9)
    return document.tobytes()


def notice(side):
    lines = dict.fromkeys(c[side]["quote"] for c in SAMPLE["changes"])
    return pdf("Campus placement drive", SAMPLE[f"{side}_notice"]["notice_date"], *lines)


@pytest.fixture
def fake_ai(monkeypatch):
    calls = []

    def answer(prompt, use_cache=True):
        side = "new" if "Report in the morning" in prompt.split("The notice:")[1] else "old"
        calls.append(side)
        return {"notice_date": SAMPLE[f"{side}_notice"]["notice_date"], "title": "Campus placement drive", "fields": fields(side)}

    monkeypatch.setattr(ai, "ask_json", answer)
    monkeypatch.setattr(upload, "OFFICE_STEPS", [])
    return calls


def send(old, new):
    pdf_type = "application/pdf"
    return client.post("/api/revisions", files={"old_file": ("v1.pdf", old, pdf_type), "new_file": ("v2.pdf", new, pdf_type)})


def test_finds_the_five_sample_changes():
    def without_status(changes):
        return [{k: v for k, v in c.items() if k != "status"} for c in changes]

    assert without_status(compare.find_changes(fields("old"), fields("new"))) == without_status(SAMPLE["changes"])


def test_nothing_changed_or_only_the_order_changed():
    assert compare.find_changes(fields("old"), fields("old")) == []
    reordered = fields("new")
    reordered["branches"] = {**reordered["branches"], "value": ["Electronics", "IT", "Computer"], "quote": "Reworded"}
    assert compare.find_changes(fields("new"), reordered) == []


def test_a_field_missing_from_the_new_notice_is_asked_about():
    new = {**fields("old"), "min_cgpa": None}
    (change,) = compare.find_changes(fields("old"), new)
    assert change["id"] == "c_min_cgpa" and change["vague"] and change["status"] == "needs_answer"


def test_upload_makes_and_saves_a_revision(fake_ai):
    answer = send(notice("old"), notice("new"))
    assert answer.status_code == 200, answer.text
    revision = answer.json()
    assert revision["id"] == "rev1" and revision["title"] == "Campus placement drive"
    assert [c["id"] for c in revision["changes"]] == [c["id"] for c in SAMPLE["changes"]]
    assert client.get("/api/revisions/rev1").json() == revision


def test_same_files_open_the_saved_result_and_keep_approvals(fake_ai):
    old, new = notice("old"), notice("new")
    first = send(old, new).json()
    first["changes"][0]["status"] = "approved"
    store.save(first)
    again = send(old, new).json()
    assert again["id"] == first["id"] and again["changes"][0]["status"] == "approved"
    assert len(fake_ai) == 2  # the AI was not asked again


def test_other_files_get_the_next_id(fake_ai):
    send(notice("old"), notice("new"))
    assert send(notice("new"), notice("old")).json()["id"] == "rev2"


def test_office_steps_run_in_order(fake_ai, monkeypatch):
    import sys
    import types

    order = []

    def step(name):
        def run(revision, students):
            order.append((name, len(students)))
            return revision

        return run

    names = [("fake_questions", "add_questions"), ("fake_rules", "add_outcomes"), ("not_written_yet", "add_tasks")]
    for module, function in names[:2]:
        monkeypatch.setitem(sys.modules, module, types.SimpleNamespace(**{function: step(function)}))
    monkeypatch.setattr(upload, "OFFICE_STEPS", names)
    assert send(notice("old"), notice("new")).status_code == 200
    assert order == [("add_questions", 4), ("add_outcomes", 4)]


def test_clear_messages_for_bad_files(fake_ai, monkeypatch):
    bad = send(b"hello", notice("new"))
    assert bad.status_code == 400 and "old notice" in bad.json()["detail"]
    monkeypatch.setattr(main, "MAX_FILE", 10)
    assert send(notice("old"), notice("new")).status_code == 413


def test_ai_problem_is_a_503_and_saves_nothing(monkeypatch):
    def broken(prompt, use_cache=True):
        raise ai.AIError("gemini: 429")

    monkeypatch.setattr(ai, "ask_json", broken)
    answer = send(notice("old"), notice("new"))
    assert answer.status_code == 503 and "429" not in answer.text
    assert store.next_id() == "rev1"
