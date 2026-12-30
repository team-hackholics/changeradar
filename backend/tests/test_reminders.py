"""The office reminds students who are stuck, at most once a day for each task."""

import pytest
from fastapi.testclient import TestClient

import main
import store
import upload

client = TestClient(main.app)
CLEAR = ["c_deadline", "c_documents", "c_branches"]
ASHA = {"student": "Asha", "title": "Upload your semester 5 marksheet"}
MEERA = {"student": "Meera", "title": "Apply for the placement drive"}


def set_time(monkeypatch, text):
    monkeypatch.setenv("DEMO_NOW", text)


@pytest.fixture(autouse=True)
def day_before(monkeypatch):
    set_time(monkeypatch, "2027-01-09T18:00:00+05:30")
    store.save(upload.run_office_steps(store.load("rev1")))


def approve(*change_ids, revision_id="rev1"):
    assert client.post(f"/api/revisions/{revision_id}/approve", json={"change_ids": list(change_ids)}).status_code == 200


def remind(revision_id="rev1"):
    reply = client.post(f"/api/revisions/{revision_id}/reminders")
    assert reply.status_code == 200, reply.text
    return reply.json()


def reminded(student):
    return [task.get("reminded_at") for task in client.get(f"/api/students/{student}/tasks").json()]


def test_only_stuck_students_get_one():
    approve(*CLEAR)
    assert remind() == {"sent": [ASHA, MEERA], "already": 0}
    assert reminded("asha") == reminded("meera") == ["2027-01-09T18:00:00+05:30"]
    assert reminded("rohan") == reminded("kabir") == []


def test_nothing_is_sent_before_the_office_approves():
    assert remind() == {"sent": [], "already": 0}


def test_a_second_click_sends_nothing_again():
    approve(*CLEAR)
    remind()
    assert remind() == {"sent": [], "already": 2}


def test_the_next_day_they_can_be_reminded_again(monkeypatch):
    approve(*CLEAR)
    remind()
    set_time(monkeypatch, "2027-01-10T17:59:00+05:30")
    assert remind()["sent"] == []
    set_time(monkeypatch, "2027-01-10T18:00:00+05:30")  # Now it is an hour late.
    assert remind()["sent"] == [ASHA, MEERA]
    assert reminded("asha") == ["2027-01-10T18:00:00+05:30"]


def test_a_finished_task_gets_none():
    approve(*CLEAR)
    client.post("/api/tasks/rev1:asha:c_documents/done")
    assert remind()["sent"] == [MEERA]


def test_nobody_is_reminded_when_there_is_time(monkeypatch):
    set_time(monkeypatch, "2027-01-06T09:00:00+05:30")
    approve(*CLEAR)
    assert remind() == {"sent": [], "already": 0}


def test_a_later_answer_keeps_the_reminder_and_info_tasks_get_none():
    approve(*CLEAR)
    remind()
    client.post("/api/revisions/rev1/questions/q_reporting_time", json={"answer": "10:00"})
    approve("c_reporting_time")
    assert reminded("asha") == ["2027-01-09T18:00:00+05:30", None]
    assert remind() == {"sent": [], "already": 2}


def test_a_draft_reminds_nobody():
    approve(*CLEAR)
    store.save({**store.load("rev1"), "status": "draft"})
    assert remind() == {"sent": [], "already": 0}


def test_open_tasks_of_the_earlier_version_are_reminded_too():
    approve(*CLEAR)
    first = store.load("rev1")
    store.save({**first, "id": "rev2", "previous_revision_id": "rev1", "tasks": [], "file_key": "other"})
    assert remind("rev2") == {"sent": [ASHA, MEERA], "already": 0}
    assert reminded("asha") == ["2027-01-09T18:00:00+05:30"]


def test_the_progress_page_shows_it():
    approve(*CLEAR)
    remind()
    students = {s["id"]: s for s in client.get("/api/revisions/rev1/progress").json()["students"]}
    assert students["asha"]["tasks"][0]["reminded_at"] == "2027-01-09T18:00:00+05:30"


def test_an_unknown_notice():
    assert client.post("/api/revisions/rev9/reminders").status_code == 404
