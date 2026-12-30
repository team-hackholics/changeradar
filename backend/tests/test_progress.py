"""Who has finished, who still has something to do, and who is stuck."""

from datetime import datetime

import pytest
from fastapi.testclient import TestClient

import main
import progress
import store
import upload

client = TestClient(main.app)
DAY_BEFORE = "2027-01-09T18:00:00+05:30"
CLEAR = ["c_deadline", "c_documents", "c_branches"]


@pytest.fixture(autouse=True)
def demo_day(monkeypatch):
    monkeypatch.setenv("DEMO_NOW", DAY_BEFORE)


@pytest.fixture
def sample():
    """The sample notice, with questions, outcomes and tasks from the real code."""
    return store.save(upload.run_office_steps(store.load("rev1")))


def approve(*change_ids):
    assert client.post("/api/revisions/rev1/approve", json={"change_ids": list(change_ids)}).status_code == 200


def answer(question_id, value):
    assert client.post(f"/api/revisions/rev1/questions/{question_id}", json={"answer": value}).status_code == 200


def states(revision_id="rev1"):
    reply = client.get(f"/api/revisions/{revision_id}/progress")
    assert reply.status_code == 200, reply.text
    return {student["id"]: student["state"] for student in reply.json()["students"]}


def test_the_demo(sample):
    assert states() == {"asha": "waiting", "rohan": "waiting", "meera": "waiting", "kabir": "nothing"}
    approve(*CLEAR)
    assert states() == {"asha": "stuck", "meera": "stuck", "rohan": "waiting", "kabir": "nothing"}
    assert client.post("/api/tasks/rev1:asha:c_documents/done").status_code == 200
    assert states() == {"meera": "stuck", "rohan": "waiting", "asha": "finished", "kabir": "nothing"}
    answer("q_min_cgpa", "yes")
    approve("c_min_cgpa")
    assert states()["rohan"] == "nothing"  # Not eligible any more, so there is nothing to do.


def test_the_most_urgent_students_come_first(sample):
    approve(*CLEAR)
    client.post("/api/tasks/rev1:asha:c_documents/done")
    assert list(states()) == ["meera", "rohan", "asha", "kabir"]


def test_the_office_can_say_the_rule_does_not_apply_to_rohan(sample):
    approve(*CLEAR)
    answer("q_min_cgpa", "no")
    assert states()["rohan"] == "waiting"  # Answered, but not approved yet.
    approve("c_min_cgpa")
    assert states()["rohan"] == "stuck"


def test_nobody_is_stuck_when_there_is_time(sample, monkeypatch):
    monkeypatch.setenv("DEMO_NOW", "2027-01-06T09:00:00+05:30")
    approve(*CLEAR)
    assert states()["asha"] == states()["meera"] == "todo"


def test_a_draft_shows_no_progress(sample):
    sample["status"] = "draft"
    store.save(sample)
    assert set(states().values()) == {"nothing"}


def test_an_open_task_from_the_earlier_version_still_counts(sample):
    approve(*CLEAR)
    later = {**store.load("rev1"), "id": "rev2", "previous_revision_id": "rev1", "tasks": [], "outcomes": []}
    store.save(later)
    assert states("rev2")["meera"] == "stuck"
    store.save({**later, "status": "draft"})
    assert states("rev2")["meera"] == "stuck"


def test_a_cancelled_task_does_not_count(sample):
    approve(*CLEAR)
    revision = store.load("rev1")
    for task in revision["tasks"]:
        task["status"] = "cancelled"
    store.save(revision)
    assert states()["asha"] == "nothing"


def test_something_to_know_is_not_something_to_do(sample):
    approve(*CLEAR)
    client.post("/api/tasks/rev1:asha:c_documents/done")
    answer("q_reporting_time", "10:00")
    approve("c_reporting_time")
    assert states()["asha"] == "finished"


def test_private_details_are_not_sent(sample):
    reply = client.get("/api/revisions/rev1/progress")
    assert "cgpa" not in reply.text.lower() and "submitted" not in reply.text


def test_an_unknown_notice():
    assert client.get("/api/revisions/rev99/progress").status_code == 404


@pytest.mark.parametrize(
    "due,stuck,words",
    [
        ("2027-01-10T18:00:00+05:30", True, "due in 24 hours"),
        ("2027-01-10T18:01:00+05:30", False, "due in 24 hours"),
        ("2027-01-10T17:00:00+05:30", True, "due in 23 hours"),
        ("2027-01-09T19:00:00+05:30", True, "due in 1 hour"),
        ("2027-01-09T18:20:00+05:30", True, "due in less than an hour"),
        ("2027-01-09T16:00:00+05:30", True, "2 hours late"),
        ("2027-01-06T17:00:00+05:30", True, "3 days late"),
        ("2027-01-14T17:00:00+05:30", False, "due in 4 days"),
        ("2027-01-10T11:30:00+00:00", True, "due in 23 hours"),
    ],
)
def test_stuck_and_time_left(due, stuck, words):
    now = datetime.fromisoformat(DAY_BEFORE)
    task = {"kind": "action", "status": "todo", "due": due}
    assert progress.is_stuck(task, now) is stuck
    assert progress.time_left(due, now) == words


@pytest.mark.parametrize("change", [{"kind": "info"}, {"status": "done"}, {"status": "waiting_approval"}, {"due": None}])
def test_never_stuck(change):
    late = {"kind": "action", "status": "todo", "due": "2027-01-01T17:00:00+05:30"}
    assert not progress.is_stuck({**late, **change}, datetime.fromisoformat(DAY_BEFORE))


@pytest.mark.parametrize("text,demo", [(DAY_BEFORE, True), ("2027-01-09T18:00", True), ("", False), ("tomorrow", False)])
def test_the_demo_date(sample, monkeypatch, text, demo):
    monkeypatch.setenv("DEMO_NOW", text)
    reply = client.get("/api/revisions/rev1/progress").json()
    assert reply["demo"] is demo
    assert (reply["now"] == DAY_BEFORE) is demo
