"""What the office decided in an earlier version still counts in the next one."""

import copy
import json
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from test_preview import third_version
from test_upload import client, fake_ai, notice  # noqa: F401

import store
import upload

SAMPLE = json.loads((store.SAMPLES / "revision.json").read_text(encoding="utf-8"))


def change(revision, field):
    return next(c for c in revision["changes"] if c["field"] == field)


def second_version(answer):
    """The sample, with the office's answer to "does the CGPA rule apply to people who applied?"."""
    revision = {**copy.deepcopy(SAMPLE), "unchanged": {}}
    revision["questions"][0]["answer"] = answer
    return store.save(upload.run_office_steps(revision))


def next_version(previous, number, **new_values):
    """A newer notice, where only these fields changed."""
    values = {**previous["unchanged"]}
    for item in previous["changes"]:
        values[item["field"]] = item["new"]["value"] if item["resolved_value"] is None else item["resolved_value"]
    values["reporting_time"] = values["reporting_time"] or "10:00"
    changes = [
        {
            "id": f"c_{field}", "field": field, "vague": False, "resolved_value": None, "status": "clear",
            "old": {"value": values[field], "page": 1, "quote": "old line"},
            "new": {"value": value, "page": 1, "quote": "new line"},
        }
        for field, value in new_values.items()
    ]  # fmt: skip
    revision = {
        **copy.deepcopy(SAMPLE), "id": f"rev{number}", "previous_revision_id": previous["id"], "file_key": f"v{number}",
        "changes": changes, "unchanged": {f: v for f, v in values.items() if f not in new_values},
        "questions": [], "outcomes": [], "tasks": [],
    }  # fmt: skip
    return store.save(upload.run_office_steps(revision))


def rohan(revision):
    return next(o for o in revision["outcomes"] if o["student_id"] == "rohan")


LATER = "2027-01-12T17:00:00+05:30"


@pytest.mark.parametrize(
    "answer,outcome", [("yes", "no_longer_eligible"), (None, "office_must_decide"), ("no", "new_task")]
)
def test_an_unchanged_rule_keeps_the_earlier_result(answer, outcome):
    third = next_version(second_version(answer), 2, deadline=LATER)
    assert rohan(third)["outcome"] == outcome


def test_someone_already_removed_is_not_told_twice():
    third = next_version(second_version("yes"), 2, deadline=LATER)
    assert rohan(third)["reason"] == (
        "CGPA 7.2 is below the minimum of 7.5, and the office already decided this in an earlier version."
    )
    assert [t["student_id"] for t in third["tasks"]] == ["asha", "meera"]


def test_an_open_question_is_explained_and_answering_it_updates_the_next_version():
    second_version(None)
    third = next_version(store.load("rev1"), 2, deadline=LATER)
    fourth = next_version(third, 3, deadline="2027-01-15T17:00:00+05:30")
    assert rohan(third)["reason"] == "The question about the CGPA rule in the earlier version is still open."
    assert rohan(fourth)["outcome"] == "office_must_decide"
    assert not [t for t in third["tasks"] + fourth["tasks"] if t["student_id"] == "rohan"]

    for answer, outcome in (("no", "new_task"), ("yes", "no_longer_eligible")):
        reply = client.post("/api/revisions/rev1/questions/q_min_cgpa", json={"answer": answer})
        assert reply.status_code == 200 and reply.json()["id"] == "rev1"
        assert rohan(store.load("rev2"))["outcome"] == outcome
        assert rohan(store.load("rev3"))["outcome"] == outcome


def test_a_relaxed_rule_lets_a_removed_student_back_in():
    third = next_version(second_version("yes"), 2, min_cgpa=7.0)
    assert rohan(third) == {
        "student_id": "rohan", "outcome": "newly_eligible", "reason": "CGPA 7.2 meets the new minimum of 7.0.",
    }  # fmt: skip
    (task,) = [t for t in third["tasks"] if t["student_id"] == "rohan"]
    assert (task["title"], task["kind"]) == ("Upload your semester 5 marksheet", "action")
    assert task["detail"] == (
        "The minimum CGPA has changed again, so your application counts. Report at 10:00 AM. "
        "Submit your semester 5 marksheet."
    )
    assert task["needs_changes"] == ["c_min_cgpa"] and task["due"] == "2027-01-10T17:00:00+05:30"


def test_a_different_rule_does_not_let_them_back_in():
    third = next_version(second_version("yes"), 2, branches=["Computer", "IT", "Electronics", "Mechanical"])
    assert rohan(third)["outcome"] == "no_longer_eligible"


def test_a_stricter_rule_asks_again_only_about_students_who_are_still_in():
    stricter = next_version(second_version("yes"), 2, min_cgpa=8.0)  # Asha has 8.1.
    assert stricter["questions"] == [] and rohan(stricter)["outcome"] == "no_longer_eligible"

    asked = next_version(second_version("no"), 2, min_cgpa=8.0)
    assert [q["id"] for q in asked["questions"]] == ["q_min_cgpa"]
    assert rohan(asked)["outcome"] == "office_must_decide"


def test_no_to_a_new_rule_does_not_answer_the_earlier_question():
    second_version(None)
    third = next_version(store.load("rev1"), 2, min_cgpa=8.0)
    third["questions"][0]["answer"] = "no"
    assert rohan(upload.run_office_steps(third))["outcome"] == "office_must_decide"


def test_two_clicks_at_the_same_moment_are_both_kept(monkeypatch):
    second_version(None)
    save = store.save

    def slow_save(revision):
        time.sleep(0.05)  # Long enough for the other click to load the old copy.
        return save(revision)

    monkeypatch.setattr(store, "save", slow_save)
    clicks = [
        ("/api/revisions/rev1/approve", {"change_ids": ["c_deadline"]}),
        ("/api/revisions/rev1/approve", {"change_ids": ["c_documents"]}),
        ("/api/revisions/rev1/questions/q_reporting_time", {"answer": "10:00"}),
    ]
    with ThreadPoolExecutor(3) as pool:
        replies = list(pool.map(lambda click: client.post(click[0], json=click[1]), clicks))
    assert [reply.status_code for reply in replies] == [200, 200, 200]
    saved = store.load("rev1")
    assert change(saved, "deadline")["status"] == change(saved, "documents")["status"] == "approved"
    assert change(saved, "reporting_time")["resolved_value"] == "10:00"


def test_the_real_upload_of_a_third_version(monkeypatch, fake_ai):  # noqa: F811
    """The same path the website uses: upload, answer yes, approve all, upload version 3."""
    client.post(
        "/api/revisions",
        files={"old_file": ("v1.pdf", notice("old"), "application/pdf"), "new_file": ("v2.pdf", notice("new"), "application/pdf")},
    )
    client.post("/api/revisions/rev1/questions/q_min_cgpa", json={"answer": "yes"})
    client.post("/api/revisions/rev1/questions/q_reporting_time", json={"answer": "10:00"})
    client.post("/api/revisions/rev1/approve", json={"change_ids": [c["id"] for c in SAMPLE["changes"]]})

    ten = {"value": "10:00", "quote": "Reporting time: 10:00 AM", "vague": False}
    later = {"value": LATER, "quote": "Submit by 12 January, 5:00 PM.", "vague": False}
    data = third_version(monkeypatch, deadline=later, reporting_time=ten)
    files = {"new_file": ("v3.pdf", data, "application/pdf")}
    third = client.post("/api/revisions", files=files, data={"previous_revision_id": "rev1", "draft": "true"}).json()
    assert (third["id"], third["status"]) == ("rev2", "draft")
    assert {o["student_id"]: o["outcome"] for o in third["outcomes"]} == {
        "asha": "new_task", "rohan": "no_longer_eligible", "meera": "new_task", "kabir": "not_affected",
    }  # fmt: skip
