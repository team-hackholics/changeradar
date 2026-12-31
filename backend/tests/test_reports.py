"""Report a mistake, and the exam date for the calendar.

The login is off here. Which account may use which call is tested in test_auth.py.
"""

import json

import pytest

import store
from test_more_notices import EXAM, NEW_SCHOLARSHIP, approve, client, exam, fact, reply_to, scholarship, task, unclear


def results(name):
    return client.get(f"/api/students/{name}/reports").json()["results"]


def report(revision, name, kind="details", text="My CGPA is 7.6 now.", code=200):
    body = {"revision_id": revision["id"], "kind": kind, "text": text}
    reply = client.post(f"/api/students/{name}/reports", json=body)
    assert reply.status_code == code, reply.text
    return reply.json()


def decide(revision, name, decision, reply="", code=200):
    answer = client.post(f"/api/revisions/{revision['id']}/reports/{name}", json={"decision": decision, "reply": reply})
    assert answer.status_code == code, answer.text
    return answer.json()


def finished(**more):
    """A scholarship with a lower income limit and an earlier deadline. Everything is approved."""
    revision = scholarship(
        max_income=fact(250000, "Family income must not be above Rs 2,50,000 a year."),
        deadline=fact("2027-01-15T17:00:00+05:30", "Submit everything by 15 January, 5:00 PM."),
        **more,
    )
    for question in revision["questions"]:
        reply_to(revision, question["id"], "yes")
    return approve(revision)


def check(saved, field):
    return next(item for item in saved["checks"] if item["field"] == field)


def test_only_a_final_result_can_be_reported():
    revision = scholarship(deadline=fact("2027-01-15T17:00:00+05:30"))
    assert results("asha") == []
    report(revision, "asha", code=409)
    approve(revision)
    assert [item["id"] for item in results("asha")] == [revision["id"]]


def test_a_report_has_the_proof_and_changes_nothing():
    revision = finished()
    before = store.load(revision["id"])
    saved = report(revision, "asha")
    after = store.load(revision["id"])

    assert saved["same"] is True and saved["decision"] is None and saved["student"] == "Asha"
    assert saved["reason"] == next(item["reason"] for item in before["outcomes"] if item["student_id"] == "asha")
    deadline, cgpa = check(saved, "deadline"), check(saved, "min_cgpa")
    assert deadline["quote"] == "Submit everything by 15 January, 5:00 PM." and deadline["yours"] is None
    assert cgpa["quote"] == "Minimum CGPA: 7.0" and cgpa["yours"] and cgpa["fits"] in (True, False)
    for key in ("outcomes", "tasks", "changes", "questions"):
        assert after[key] == before[key]
    assert [line["who"] for line in after["log"][-2:]] == ["Asha", "ChangeRadar"]


def test_the_family_income_is_never_shown():
    revision = finished()
    for student in store.load_students():
        saved = report(revision, student["id"])
        assert check(saved, "max_income")["yours"] in ("Within the limit", "Above the limit")
        income = student.get("family_income", student["scholarship"].get("family_income"))
        assert income and str(income) not in json.dumps({**saved, "checks": [{**c, "value": None} for c in saved["checks"]]})


def test_a_finished_task_counts_as_sent():
    revision = finished(documents=NEW_SCHOLARSHIP["documents"])
    todo = next(item for item in store.load(revision["id"])["tasks"] if item["kind"] == "action" and item["status"] == "todo")
    name = todo["student_id"]
    assert "finished" not in results(name)[0]["reason"]
    assert client.post(f"/api/tasks/{todo['id']}/done").status_code == 200
    saved = report(revision, name)
    assert saved["same"] is True and check(saved, "documents")["fits"] is True
    assert saved["reason"] == results(name)[0]["reason"] and saved["reason"].endswith("The task for this is finished now.")


def test_checking_again_uses_the_student_record_of_today(monkeypatch):
    revision = finished()
    people = store.load_students()
    fits = next(item["student_id"] for item in revision["outcomes"] if item["outcome"] != "no_longer_eligible")
    for person in people:
        if person["id"] == fits:
            person["cgpa"] = 4.0
            person["scholarship"]["applied"] = False
    monkeypatch.setattr(store, "load_students", lambda: people)
    saved = report(revision, fits)
    assert saved["same"] is False and check(saved, "min_cgpa")["fits"] is False and check(saved, "min_cgpa")["yours"] == "4.0"


def test_the_office_answers_and_the_student_sees_it():
    revision = finished()
    report(revision, "asha")
    report(revision, "asha", code=409)  # One open report is enough.
    report(revision, "meera")
    assert [item["student_id"] for item in client.get("/api/reports").json()] == ["asha", "meera"]

    assert "what happens next" in decide(revision, "asha", "wrong", "  ", code=400)["detail"]
    decide(revision, "asha", "maybe", code=400)
    decide(revision, "asha", "wrong", "We will correct your CGPA today.")
    decide(revision, "asha", "right", code=409)  # Already answered.
    decide(revision, "kabir", "right", code=409)  # Never reported.
    assert [item["student_id"] for item in client.get("/api/reports").json()] == ["meera"]

    mine = client.get("/api/students/asha/reports").json()["reports"]
    assert [(item["decision"], item["reply"]) for item in mine] == [("wrong", "We will correct your CGPA today.")]
    assert client.get("/api/students/kabir/reports").json()["reports"] == []
    report(revision, "asha", text="It is still wrong.")  # After an answer, a new report is fine.


@pytest.mark.parametrize("kind, text", [("details", "   "), ("details", "a" * 301), ("nonsense", "Wrong.")])
def test_a_report_that_is_not_complete(kind, text):
    revision = finished()
    report(revision, "asha", kind, text, code=400)
    assert "reports" not in store.load(revision["id"])


def test_wrong_ids_and_old_copies():
    revision = finished()
    report({"id": "rev99"}, "asha", code=404)
    report(revision, "nobody", code=404)
    report(revision, "asha")
    saved = store.load(revision["id"])
    saved["status"] = "archived"
    store.save(saved)
    decide(revision, "asha", "right", code=409)
    report(revision, "meera", code=409)
    assert results("asha") == [] and client.get("/api/reports").json() == []


def test_the_newest_finished_notice_counts():
    first = approve(exam(hall=fact("Hall B", "Venue: Hall B")))
    second = exam(first["id"], first["fields"], hall=fact("Hall C", "Venue: Hall C"))
    assert [item["id"] for item in results("asha")] == [first["id"]]  # The office is still busy with the second.
    approve(second)
    assert [item["id"] for item in results("asha")] == [second["id"]]


def test_an_exam_report_says_what_the_office_confirmed():
    revision = exam(exam_time=unclear("Exam: 18 January 2027, in the afternoon"))
    reply_to(revision, "q_exam_time", "2027-01-18T14:00")
    approve(revision)
    time = check(report(revision, "asha", "notice", "The time is wrong."), "exam_time")
    assert time["confirmed"] is True and time["quote"] == "Exam: 18 January 2027, in the afternoon"
    assert task("asha", "Your exam is now on 18 January, 2:00 PM")["event"] == {
        "name": "Mathematics exam", "starts": "2027-01-18T14:00:00+05:30",
    }  # fmt: skip


def test_a_student_without_subjects_can_report_an_exam(monkeypatch):
    """The column with the subjects is optional in the student list."""
    everyone = [{**student, "subjects": []} if student["id"] == "asha" else student for student in store.load_students()]
    monkeypatch.setattr(store, "load_students", lambda: everyone)
    revision = approve(exam(hall=fact("Hall B", "Venue: Hall B")))
    assert check(report(revision, "asha", "details", "I take Mathematics."), "subject")["yours"] == "none"


def test_only_the_exam_time_has_an_event():
    approve(exam(hall=fact("Hall B", "Venue: Hall B"), exam_time=fact("2027-01-19T10:00:00+05:30", "Exam: 19 January 2027")))
    tasks = client.get("/api/students/asha/tasks").json()
    assert [item["title"] for item in tasks if "event" in item] == ["Your exam is now on 19 January, 10:00 AM"]
    assert EXAM["hall"]["value"] == "Hall A"
