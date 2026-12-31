"""Anyone can start the sample again, and no other notice is ever touched."""

import json

import pymupdf
import pytest
from fastapi.testclient import TestClient

import ai
import main
import reader
import sample
import store
import upload as uploads  # This file has its own upload().

client = TestClient(main.app)
V1, V2 = ((store.SAMPLES / f"notice_v{number}.pdf").read_bytes() for number in (1, 2))
CLEAR = ["c_deadline", "c_documents", "c_branches"]


@pytest.fixture(autouse=True)
def saved_readings(monkeypatch):
    answers = json.loads(ai.BACKUP.read_text(encoding="utf-8"))

    old, new = (answers[ai.question_key(reader.make_prompt(reader.read_pdf(data)))] for data in (V1, V2))

    def answer(prompt):
        return json.dumps(new if "Report in the morning" in prompt.split("The notice:")[1] else old)

    monkeypatch.setattr(ai, "PROVIDERS", [("gemini", answer)])


def start(code=200):
    reply = client.post("/api/sample")
    assert reply.status_code == code, reply.text
    return reply.json()


def post(path, code=200, **body):
    reply = client.post(f"/api/{path}", json=body)
    assert reply.status_code == code, reply.text
    return reply.json()


def upload(path="/api/revisions", old=V1, new=V2, **data):
    reply = client.post(path, files={"old_file": ("notice_v1.pdf", old), "new_file": ("notice_v2.pdf", new)}, data=data)
    assert reply.status_code == 200, reply.text
    return reply.json()


def use(revision):
    post(f"revisions/{revision['id']}/publish")
    post(f"revisions/{revision['id']}/approve", change_ids=CLEAR)


def tasks(student):
    return client.get(f"/api/students/{student}/tasks").json()


def status(revision_id):
    return client.get(f"/api/revisions/{revision_id}").json()["status"]


def test_a_used_sample_starts_again_as_a_clean_draft():
    first = start()
    assert first["status"] == "draft" and len(first["changes"]) == 5
    use(first)
    assert len(tasks("asha")) == 1
    second = start()
    assert second["id"] != first["id"] and second["status"] == "draft"
    assert all(change["status"] != "approved" for change in second["changes"])
    assert tasks("asha") == []
    assert status(first["id"]) == "archived" and len(store.load("rev1")["tasks"]) == 2  # Set aside, not deleted.
    use(second)
    assert len(tasks("asha")) == 1  # Not twice.


def test_an_unused_sample_just_opens():
    assert start()["id"] == start()["id"]


def test_a_draft_with_an_answer_starts_again():
    first = start()
    post(f"revisions/{first['id']}/questions/q_min_cgpa", answer="yes")
    assert start()["id"] != first["id"]


def test_uploading_the_same_files_opens_the_new_copy():
    use(start())
    second = start()
    assert upload()["id"] == second["id"]


def test_copies_of_students_and_newer_versions_start_again_too():
    start()
    own = upload("/api/students/asha/notices")
    post(f"revisions/{own['id']}/approve", change_ids=CLEAR)
    office = start()
    assert status(own["id"]) == "archived" and tasks("asha") == []
    assert client.get("/api/students/asha/notices").json() == []
    use(office)
    third = store.save({**store.load(office["id"]), "id": "rev50", "file_key": "third", "previous_revision_id": office["id"]})
    fourth = store.save({**third, "id": "rev51", "file_key": "fourth", "previous_revision_id": "rev50"})
    start()
    assert status(third["id"]) == status(fourth["id"]) == "archived"


def test_other_notices_are_never_touched():
    document = pymupdf.open(stream=V1)
    document[0].insert_text((72, 700), "Another notice")
    other = upload(old=document.tobytes())
    post(f"revisions/{other['id']}/approve", change_ids=CLEAR)
    before = store.load(other["id"])
    use(start())
    start()
    assert store.load(other["id"]) == before


def test_an_old_copy_cannot_be_changed():
    first = start()
    use(first)
    start()
    assert "started again" in post(f"revisions/{first['id']}/approve", code=409, change_ids=["c_deadline"])["detail"]
    post(f"revisions/{first['id']}/questions/q_reporting_time", code=409, answer="10:00")
    assert post(f"revisions/{first['id']}/publish")["status"] == "archived"
    assert post(f"revisions/{first['id']}/reminders") == {"sent": [], "already": 0}


def test_nothing_is_lost_if_the_ai_fails(monkeypatch):
    use(start())

    def broken(prompt):
        raise ai.AIError("limit")

    monkeypatch.setattr(ai, "ask_json", lambda *args, **kwargs: broken(""))
    start(code=503)
    assert status("rev1") == "published" and len(tasks("asha")) == 1


def test_a_clear_message_if_the_ai_misreads_our_own_sample(monkeypatch):
    def wrong(*args, **kwargs):
        raise uploads.BadNotice("This does not look like a notice.")

    monkeypatch.setattr(sample, "start", wrong)
    assert "try again" in start(code=503)["detail"]
