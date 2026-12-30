"""When both AIs are at their limit, our sample notices still work from saved readings."""

import json

import pymupdf
import pytest
from fastapi.testclient import TestClient

import ai
import main
import reader
import store

client = TestClient(main.app)
SAMPLE = json.loads((store.SAMPLES / "revision.json").read_text(encoding="utf-8"))
V1, V2 = ((store.SAMPLES / f"notice_v{number}.pdf").read_bytes() for number in (1, 2))


@pytest.fixture(autouse=True)
def both_at_their_limit(monkeypatch):
    def limit(prompt):
        raise RuntimeError("limit reached")

    monkeypatch.setattr(ai, "PROVIDERS", [("gemini", limit), ("groq", limit)])


def upload(old=V1, new=V2):
    return client.post("/api/revisions", files={"old_file": ("v1.pdf", old), "new_file": ("v2.pdf", new)})


def test_the_demo_works_and_says_that_it_used_a_saved_reading():
    """If this fails after a change to the prompt or a sample notice, run save_backup.py again."""
    reply = upload()
    assert reply.status_code == 200, reply.text
    revision = reply.json()
    assert revision["old_notice"]["saved_reading"] and revision["new_notice"]["saved_reading"]
    for got, wanted in zip(revision["changes"], SAMPLE["changes"], strict=True):
        assert (got["field"], got["old"], got["new"]) == (wanted["field"], wanted["old"], wanted["new"])
    assert {o["student_id"]: o["outcome"] for o in revision["outcomes"]} == {
        o["student_id"]: o["outcome"] for o in SAMPLE["outcomes"]
    }


def test_any_other_notice_still_needs_the_ai():
    document = pymupdf.open(stream=V1)
    document[0].insert_text((72, 700), "One more line")
    reply = upload(old=document.tobytes())
    assert reply.status_code == 503
    assert store.load_all() == []


def test_a_saved_reading_is_not_kept_so_the_ai_is_asked_again():
    prompt = reader.make_prompt(reader.read_pdf(V1))
    assert ai.ask_json(prompt)["_provider"] == "backup"
    assert not ai.CACHE.exists()


def test_tests_of_the_real_ai_never_get_a_saved_reading():
    with pytest.raises(ai.AIError):
        ai.ask_json(reader.make_prompt(reader.read_pdf(V1)), use_cache=False)


def test_the_page_does_not_say_it_when_the_ai_worked(monkeypatch):
    saved = json.loads(ai.BACKUP.read_text(encoding="utf-8"))
    monkeypatch.setattr(ai, "PROVIDERS", [("gemini", lambda prompt: json.dumps(saved[ai.question_key(prompt)]))])
    revision = upload().json()
    assert "saved_reading" not in revision["old_notice"] and "saved_reading" not in revision["new_notice"]
