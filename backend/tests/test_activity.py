"""The activity log says who did what. Something that failed is never in it."""

import json

import pytest
from fastapi.testclient import TestClient

import ai
import main
import store

client = TestClient(main.app)
CLEAR = ["c_deadline", "c_documents", "c_branches"]


@pytest.fixture(autouse=True)
def saved_readings_and_demo_day(monkeypatch):
    monkeypatch.setenv("DEMO_NOW", "2027-01-09T18:00:00+05:30")
    answers = json.loads(ai.BACKUP.read_text(encoding="utf-8"))
    monkeypatch.setattr(ai, "PROVIDERS", [("gemini", lambda prompt: json.dumps(answers[ai.question_key(prompt)]))])


def upload(path="/api/revisions", **data):
    files = {side: (name, (store.SAMPLES / name).read_bytes()) for side, name in [("old_file", "notice_v1.pdf"), ("new_file", "notice_v2.pdf")]}
    reply = client.post(path, files=files, data=data)
    assert reply.status_code == 200, reply.text
    return reply.json()


def post(path, code=200, **body):
    reply = client.post(f"/api/{path}", json=body)
    assert reply.status_code == code, reply.text


def log(revision_id="rev1"):
    return [f"{entry['who']}: {entry['what']}" for entry in client.get(f"/api/revisions/{revision_id}").json()["log"]]


UPLOADED = ["Office: Uploaded notice_v2.pdf, to compare with notice_v1.pdf", "ChangeRadar: Found 5 changes and asked 2 questions"]


def test_the_whole_demo():
    upload()
    post("revisions/rev1/approve", change_ids=CLEAR)
    post("revisions/rev1/reminders")
    post("tasks/rev1:asha:c_documents/done")
    post("revisions/rev1/questions/q_reporting_time", answer="10:00")
    post("revisions/rev1/questions/q_min_cgpa", answer="yes")
    questions = {q["id"]: q["text"] for q in store.load("rev1")["questions"]}
    assert log() == UPLOADED + [
        "Office: Approved: deadline, documents, branches",
        "Office: Reminded Asha and Meera",
        "Asha: Finished: Upload your semester 5 marksheet",
        f"Office: Answered “{questions['q_reporting_time']}” with: 10:00 AM",
        f"Office: Answered “{questions['q_min_cgpa']}” with: Yes",
    ]


def test_reminders_are_still_saved_on_the_task():
    upload()
    post("revisions/rev1/approve", change_ids=CLEAR)
    post("revisions/rev1/reminders")
    post("revisions/rev1/reminders")
    assert log()[-1] == "Office: Reminded Asha and Meera" and len(log()) == 4  # Once, not twice.
    assert sum("reminded_at" in task for task in store.load("rev1")["tasks"]) == 2


def test_a_draft_and_publishing_it():
    upload(draft="true")
    post("revisions/rev1/publish")
    post("revisions/rev1/publish")
    assert log() == ["Office: Uploaded notice_v2.pdf as a draft, to compare with notice_v1.pdf", UPLOADED[1], "Office: Published the notice"]


def test_nothing_that_failed_and_nothing_twice():
    upload()
    upload()
    post("revisions/rev1/approve", code=409, change_ids=["c_min_cgpa"])
    post("revisions/rev1/questions/q_reporting_time", code=400, answer="soon")
    assert log() == UPLOADED
    post("revisions/rev1/approve", change_ids=["c_deadline"])
    post("revisions/rev1/approve", change_ids=["c_deadline", "c_documents"])
    post("revisions/rev1/approve", change_ids=["c_documents"])
    assert log()[2:] == ["Office: Approved: deadline", "Office: Approved: documents"]


def test_a_student_who_uploads_it_is_named():
    own = upload("/api/students/asha/notices")
    post(f"revisions/{own['id']}/approve", change_ids=["c_deadline"])
    assert log(own["id"])[0].startswith("Asha: Uploaded") and log(own["id"])[-1] == "Asha: Approved: deadline"


def test_the_times_are_real_not_the_demo_date():
    assert not upload()["log"][0]["at"].startswith("2027-01-09T18:00:00")


def test_the_sample_without_a_log_still_works():
    post("revisions/rev1/approve", change_ids=["c_deadline"])
    assert log() == ["Office: Approved: deadline"]
