"""The home pages show what really happened, and never more than the office approved."""

import pytest
from fastapi.testclient import TestClient
from test_third_version import next_version

import ai
import main
import store

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setattr(ai, "PROVIDERS", [])  # The saved readings of the sample notices.
    monkeypatch.setenv("DEMO_NOW", "2027-01-09T18:00:00+05:30")


def pdf(name):
    return (name, (store.SAMPLES / name).read_bytes(), "application/pdf")


def call(method, path, **data):
    reply = client.request(method, f"/api/{path}", **data)
    assert reply.status_code == 200, reply.text
    return reply.json()


def upload(kind="notice", draft=False, to="revisions"):
    return call("POST", to, files={"old_file": pdf(f"{kind}_v1.pdf"), "new_file": pdf(f"{kind}_v2.pdf")}, data={"draft": draft})


def answer(revision, question_id, value):
    call("POST", f"revisions/{revision['id']}/questions/{question_id}", json={"answer": value})


def approve(revision, *change_ids):
    ids = change_ids or [change["id"] for change in revision["changes"]]
    call("POST", f"revisions/{revision['id']}/approve", json={"change_ids": list(ids)})


def finish(revision):
    for question in revision["questions"]:
        answer(revision, question["id"], {"yes_no": "yes"}.get(question["answer_type"], "10:00"))
    approve(revision)


def notice():
    return call("GET", "home")["notices"][0]


def states():
    return {step["name"]: step["state"] for step in notice()["steps"]}


def mine(student):
    return call("GET", f"students/{student}/home")


def test_nothing_uploaded_yet():
    assert call("GET", "home")["notices"] == []
    home = mine("asha")
    assert (home["tasks"], home["notices"]) == ([], [])
    assert home["student"]["branch"] == "Computer"


def test_the_agent_goes_step_by_step():
    revision = upload(draft=True)
    assert notice()["needs"] == "publish"
    assert states() == {"Compare": "done", "Decide": "done", "Ask": "you", "Act": "you", "Follow up": "later"}

    call("POST", f"revisions/{revision['id']}/publish")
    assert (notice()["needs"], notice()["questions"], notice()["changes"]) == ("answer", 2, 5)
    assert "minimum CGPA and reporting time" in notice()["steps"][2]["text"]

    answer(revision, "q_min_cgpa", "yes")
    answer(revision, "q_reporting_time", "10:00")
    assert notice()["needs"] == "approve"
    assert (states()["Ask"], states()["Act"]) == ("done", "you")

    approve(revision)
    assert (notice()["needs"], notice()["stuck"]) == ("remind", 2)
    assert states() == {"Compare": "done", "Decide": "done", "Ask": "done", "Act": "done", "Follow up": "you"}

    call("POST", f"revisions/{revision['id']}/reminders")
    assert (notice()["needs"], states()["Follow up"]) == (None, "now")

    for student in ("asha", "meera"):
        for task in mine(student)["tasks"]:
            if task["kind"] == "action":
                call("POST", f"tasks/{task['id']}/done")
    assert (states()["Follow up"], notice()["stuck"]) == ("done", 0)


def test_the_steps_only_read():
    revision = upload()
    before = store.load(revision["id"])
    call("GET", "home")
    mine("asha")
    assert store.load(revision["id"]) == before


def test_a_student_sees_nothing_before_everything_is_approved():
    revision = upload()
    approve(revision, "c_deadline", "c_documents", "c_branches")
    assert all(mine(student)["notices"] == [] for student in ("asha", "rohan", "meera", "kabir"))
    assert [task["title"] for task in mine("asha")["tasks"]] == ["Upload your semester 5 marksheet"]
    assert mine("rohan")["tasks"] == []  # Nothing tells Rohan that the office is deciding.

    finish(revision)
    outcomes = {student: mine(student)["notices"][0]["outcome"] for student in ("asha", "rohan", "meera", "kabir")}
    assert outcomes == {
        "asha": "new_task",
        "rohan": "no_longer_eligible",
        "meera": "newly_eligible",
        "kabir": "not_affected",
    }


def test_what_a_student_gets():
    finish(upload())
    home = mine("asha")
    task = home["tasks"][0]
    assert (task["time_left"], task["stuck"]) == ("due in 23 hours", True)
    assert (task["before"], task["quote"]) == (
        "Applicants must submit a resume by 14 January, 5:00 PM.",
        "Applicants must submit a resume and semester 5 marksheet by 10 January, 5:00 PM.",
    )
    time = next(change for change in home["notices"][0]["changes"] if change["field"] == "reporting_time")
    assert (time["old"], time["new"]) == ("09:30", "10:00")  # The office's answer, not the unclear line.
    assert home["demo"] is True


@pytest.mark.parametrize("student", ["asha", "rohan", "meera", "kabir"])
def test_the_family_income_is_never_sent(student):
    upload("scholarship")
    income = next(item["family_income"] for item in store.load_students() if item["id"] == student)
    reply = client.get(f"/api/students/{student}/home").text
    assert "family_income" not in reply and str(income) not in reply


def test_scholarship_and_exam_notices_are_there_too():
    for kind, question, value in (("scholarship", "q_max_income", "yes"), ("exam", "q_exam_time", "2027-01-18T14:00")):
        revision = upload(kind)
        answer(revision, question, value)
        approve(revision)
    assert [item["notice_type"] for item in call("GET", "home")["notices"]] == ["exam", "scholarship"]
    assert [item["notice_type"] for item in mine("meera")["notices"]] == ["exam", "scholarship"]


def test_an_own_notice_is_private_until_the_office_has_the_same():
    own = upload(to="students/asha/notices")
    finish(own)
    assert [item["own"] for item in mine("asha")["notices"]] == [True]
    assert mine("rohan")["notices"] == []
    assert call("GET", "home")["notices"] == []

    finish(upload())
    assert [item["own"] for item in mine("asha")["notices"]] == [False]


def test_only_the_newest_version_and_never_an_old_sample():
    first = upload()
    finish(first)
    files = {"new_file": pdf("notice_v3.pdf")}
    second = call("POST", "revisions", files=files, data={"previous_revision_id": first["id"]})
    assert [item["id"] for item in mine("asha")["notices"]] == [first["id"]]  # Until the new one is approved.
    finish(second)
    assert [item["id"] for item in mine("asha")["notices"]] == [second["id"]]
    assert [(item["id"], item["replaced"], item["needs"] is None) for item in call("GET", "home")["notices"]][1] == (first["id"], True, True)

    call("POST", "sample")
    call("POST", "sample")
    assert "archived" not in {item["status"] for item in call("GET", "home")["notices"]}


def test_a_student_who_does_not_exist():
    assert client.get("/api/students/nobody/home").status_code == 404


def test_the_news_is_what_others_did():
    assert call("GET", "home")["news"] == []
    revision = upload()
    finish(revision)
    task = mine("asha")["tasks"][0]["id"]
    call("POST", f"tasks/{task}/done")
    news = call("GET", "home")["news"]
    assert [(line["who"], line["what"]) for line in news] == [
        ("Asha", "Finished: Upload your semester 5 marksheet"),
        ("ChangeRadar", "Found 5 changes and asked 2 questions"),
    ]
    assert (news[0]["id"], news[0]["title"]) == (revision["id"], "Campus placement drive")


def test_a_students_own_notice_is_not_news():
    upload(to="students/asha/notices")
    assert call("GET", "home")["news"] == []


def test_only_the_newest_news():
    revision = store.load(upload()["id"])
    revision["log"] += [{"at": f"2099-01-01T10:00:{number:02}+05:30", "who": "Asha", "what": str(number)} for number in range(30)]
    store.save(revision)
    news = call("GET", "home")["news"]
    assert len(news) == 20
    assert news[0]["what"] == "29"


def report(revision, student):
    call("POST", f"students/{student}/reports", json={"revision_id": revision["id"], "kind": "details", "text": "My CGPA is 7.6."})


def test_a_waiting_report_needs_the_office():
    revision = upload()
    finish(revision)
    assert (notice()["needs"], notice()["reports"]) == ("remind", 0)
    report(revision, "rohan")
    assert (notice()["needs"], notice()["reports"], states()["Follow up"]) == ("report", 1, "you")
    assert notice()["steps"][-1]["text"].startswith("Rohan reported a mistake.")
    call("POST", f"revisions/{revision['id']}/reports/rohan", json={"decision": "right", "reply": ""})
    assert (notice()["needs"], notice()["reports"]) == ("remind", 0)


def test_a_report_about_a_replaced_notice_still_waits():
    first = upload()
    finish(first)
    report(first, "rohan")
    finish(next_version(store.load(first["id"]), 2, reporting_time="11:00"))
    newest, old = call("GET", "home")["notices"]
    assert (old["replaced"], old["needs"]) == (True, "report")
    assert newest["needs"] != "report"
