"""The exam form and its fee: the two tasks, the paid list, and newer versions of the notice."""

import pytest
from fastapi.testclient import TestClient
from test_auth import get, post
from test_languages import both, check, pair
from test_more_notices import EXAM, approve, asks, exam, fact, notice, outcomes, reason, reply_to, sees, task, unclear

import ai
import auth
import in_line
import main
import messages
import store

client = TestClient(main.app)
FORM, FEE = "Fill the exam form", "Pay the exam fee"
# Mathematics for all four branches, so Asha, Meera and Kabir have it. Rohan takes Statistics.
WITH_FORM = {
    **EXAM,
    "branches": fact(["Computer", "IT", "Electronics", "Mechanical"], "For: Computer, IT, Electronics, Mechanical"),
    "deadline": fact("2027-01-20T17:00:00+05:30", "Last date for the form and the fee: 20 January 2027, 5:00 PM"),
    "fee": fact(1200, "Exam fee: Rs 1,200"),
}
EARLIER = fact("2027-01-15T17:00:00+05:30", "Last date for the form and the fee: 15 January 2027, 5:00 PM")


def form(previous=None, old=WITH_FORM, **new):
    return exam(previous, old, **new)


def approved(previous=None, old=WITH_FORM, **new):
    revision = form(previous, old, **(new or {"deadline": EARLIER}))
    approve(revision)
    return revision


def paid(revision, text, code=200):
    reply = client.post(f"/api/revisions/{revision['id']}/paid", files={"file": ("paid.csv", text.encode(), "text/csv")})
    assert reply.status_code == code, reply.text
    return reply.json()


def finish(name, title, code=200):
    reply = client.post(f"/api/tasks/{task(name, title)['id']}/done")
    assert reply.status_code == code, reply.text
    return reply.json()


# The tasks


def test_every_student_with_the_exam_gets_both_tasks():
    revision = approved()
    assert sees("asha") == sees("meera") == sees("kabir") == [FORM, FEE]
    assert sees("rohan") == []
    first, second = task("asha", FORM), task("asha", FEE)
    assert first["id"] == f"{revision['id']}:asha:c_deadline" and second["id"] == f"{revision['id']}:asha:c_fee"
    assert first["due"] == second["due"] == "2027-01-15T17:00:00+05:30"
    assert first["detail"] == "This is about your Mathematics exam. The deadline is 5 days earlier. Fill it on the college’s own site, not here."
    assert second["detail"] == "This is about your Mathematics exam. The fee is ₹1,200. Pay it on the college’s own site, not here."
    assert first["quote"] == EARLIER["quote"] and second["quote"] == "Exam fee: Rs 1,200"
    assert "confirmed_by" not in first and second["confirmed_by"] == "office"
    assert reason(revision, "asha") == "Takes Mathematics, and the form deadline has changed."


def test_they_wait_for_the_approval():
    form(deadline=EARLIER)
    assert sees("asha") == []


def test_also_when_the_deadline_and_the_fee_did_not_change():
    revision = form(hall=fact("Hall B", "Venue: Hall B"))
    approve(revision)
    assert sees("asha") == ["Your exam is now in Hall B", FORM, FEE]
    assert task("asha", FORM)["quote"] == WITH_FORM["deadline"]["quote"]


def test_nothing_else_changed_but_the_form_is_still_to_be_filled():
    revision = form(hall=fact("Hall B", "Venue: Hall B"), branches=fact(["Computer"], "For: Computer"))
    assert outcomes(revision)["asha"] == "new_task"
    same = form()
    assert outcomes(same)["asha"] == "new_task" and outcomes(same)["rohan"] == "not_affected"
    assert reason(same, "asha") == "Takes Mathematics, and the exam form is still to be filled."


def test_a_draft_shows_them_only_after_it_is_published():
    revision = store.save({**form(), "status": "draft"})
    for item in revision["tasks"]:
        item["status"] = "waiting_approval"
    store.save(revision)
    assert sees("asha") == []
    assert client.post(f"/api/revisions/{revision['id']}/publish").status_code == 200
    assert sees("asha") == [FORM, FEE]


def test_a_student_who_is_new_in_the_exam_gets_them_too():
    old = {**WITH_FORM, "branches": fact(["Computer", "IT"], "For: Computer, IT")}
    approve(form(old=old, branches=WITH_FORM["branches"]))
    assert sees("meera")[0] == "You now have the Mathematics exam" and sees("meera")[-2:] == [FORM, FEE]


def test_no_tasks_while_the_deadline_is_unclear():
    revision = form(deadline=unclear("Fill the form by next week."))
    assert asks(revision) == {
        "q_deadline": "The first notice said 20 January, 5:00 PM. The new one says “Fill the form by next week”. "
        "What is the last date and time for the exam form?"
    }
    assert revision["tasks"] == []
    reply_to(revision, "q_deadline", "2027-01-15T17:00")
    approve(revision)
    assert sees("asha") == [FORM, FEE]
    assert "did not give a clear form deadline, so the office confirmed this one" in task("asha", FORM)["detail"]


def test_no_fee_task_while_the_fee_is_unclear():
    revision = form(deadline=EARLIER, fee=unclear("The fee will be told soon."))
    approve(revision, "deadline")
    assert sees("asha") == [FORM]
    assert asks(revision)["q_fee"].endswith("What is the exam fee, in rupees?")
    for wrong in ("0", "-5", "12.5", "soon", "1200000000", ""):
        reply_to(revision, "q_fee", wrong, code=400)
    reply_to(revision, "q_fee", "1,500")
    approve(revision, "fee")
    assert sees("asha") == [FORM, FEE]
    assert "The fee is ₹1,500." in task("asha", FEE)["detail"]
    assert "Answered" in str(store.load(revision["id"])["log"]) and "with: ₹1,500" in str(store.load(revision["id"])["log"])


def test_an_exam_notice_without_a_form_is_as_before():
    revision = exam(hall=fact("Hall B", "Venue: Hall B"))
    approve(revision)
    assert sees("asha") == ["Your exam is now in Hall B"]
    paid(revision, "id\nasha\n", code=409)


def test_an_exam_saved_before_we_read_these_two_still_opens():
    revision = exam(hall=fact("Hall B", "Venue: Hall B"))
    for part in ("unchanged", "fields"):
        for field in ("deadline", "fee"):
            revision[part].pop(field, None)
    files = {"file_name": "exam.pdf", "notice_date": "2027-01-05"}
    store.save({**revision, "status": "draft", "old_notice": files, "new_notice": files})
    assert client.get(f"/api/revisions/{revision['id']}").status_code == 200
    assert client.post(f"/api/revisions/{revision['id']}/publish").status_code == 200
    approve(revision)
    assert client.get(f"/api/revisions/{revision['id']}/progress").status_code == 200
    assert client.get("/api/home").status_code == 200 and client.get("/api/students/asha/home").status_code == 200
    # Its next version can have both.
    old = {field: value for field, value in revision["fields"].items()}
    approve(notice("exam", old, {**old, "deadline": EARLIER, "fee": WITH_FORM["fee"]}, revision["id"]))
    assert sees("asha")[-2:] == [FORM, FEE]


# Who can finish what


def test_a_student_can_finish_the_form_but_not_the_fee():
    approved()
    assert finish("asha", FORM)["status"] == "done"
    assert finish("asha", FEE, code=409)["detail"] == "Only the office can mark the fee as paid."
    assert task("asha", FEE)["status"] == "todo"


@pytest.fixture
def real_login(monkeypatch):
    monkeypatch.delitem(main.app.dependency_overrides, auth.check)


def test_only_the_office_can_upload_the_paid_list(real_login):
    revision = form(deadline=EARLIER)
    ids = [change["id"] for change in revision["changes"]]
    assert post(f"/api/revisions/{revision['id']}/approve", "office", json={"change_ids": ids}).status_code == 200
    path, file = f"/api/revisions/{revision['id']}/paid", {"file": ("paid.csv", b"id\nasha\n", "text/csv")}
    assert post(path, "asha", files=file).status_code == 403
    assert client.post(path, files=file).status_code == 401
    fee = f"{revision['id']}:asha:c_fee"
    assert post(f"/api/tasks/{fee}/done", "asha").status_code == 409
    assert post(path, "office", files=file).json()["paid"] == ["Asha"]
    assert {item["id"]: item["status"] for item in get("/api/students/asha/tasks", "asha").json()}[fee] == "done"


# The paid list


def test_the_paid_list_marks_the_fee():
    revision = approved()
    result = paid(revision, "\ufeffID,Name,Amount\nAsha,x,1200\n meera ,y,1200\nrohan,z,1200\nnobody,n,1200\nasha,x,1200\n\n")
    assert result == {"paid": ["Asha", "Meera"], "already": [], "no_fee": ["Rohan"], "unknown": ["nobody"]}
    assert sees("asha") == sees("meera") == [FORM] and sees("kabir") == [FORM, FEE]
    assert store.load(revision["id"])["log"][-1]["who"] == "Office"
    assert store.load(revision["id"])["log"][-1]["what"] == "Uploaded the paid list. Exam fee paid: Asha, Meera"


def test_the_same_list_twice_changes_nothing():
    revision = approved()
    paid(revision, "id\nasha\n")
    before = store.load(revision["id"])
    assert paid(revision, "id\nasha\n") == {"paid": [], "already": ["Asha"], "no_fee": [], "unknown": []}
    assert store.load(revision["id"]) == before


@pytest.mark.parametrize("text", ["", "name\nasha\n", "id\n\n", "id\n" + "a\n" * 200_000])
def test_a_wrong_file(text):
    paid(approved(), text, code=400)


def test_not_before_the_notice_is_published():
    revision = form(deadline=EARLIER)
    store.save({**revision, "status": "draft"})
    paid(revision, "id\nasha\n", code=409)


def test_progress_shows_who_is_left():
    revision = approved()
    for name in ("asha", "meera"):
        finish(name, FORM)
    paid(revision, "id\nasha\n")
    students = {item["id"]: item for item in client.get(f"/api/revisions/{revision['id']}/progress").json()["students"]}
    assert {name: item["state"] for name, item in students.items()} == {
        "asha": "finished", "meera": "todo", "kabir": "todo", "rohan": "nothing",
    }  # fmt: skip
    assert [(item["status"], item["confirmed_by"]) for item in students["meera"]["tasks"]] == [("done", None), ("todo", "office")]


# Newer versions


def test_a_newer_version_does_not_ask_again():
    first = approved()
    finish("asha", FORM)
    paid(first, "id\nasha\nmeera\n")
    second = {**WITH_FORM, "deadline": EARLIER}
    later = approved(first["id"], second, deadline=fact("2027-01-13T17:00:00+05:30", "Last date: 13 January 2027, 5:00 PM"))
    assert sees("asha") == []
    assert sees("meera") == [FORM] and sees("kabir") == [FORM, FEE]
    assert task("kabir", FEE)["due"] == task("meera", FORM)["due"] == "2027-01-13T17:00:00+05:30"
    assert outcomes(later)["asha"] == "not_affected"  # A new last date is no news to someone who has done both.
    # And one more, which must still remember the first one.
    last = approved(later["id"], store.load(later["id"])["fields"], hall=fact("Hall C", "Venue: Hall C"))
    assert sees("asha") == ["Your exam is now in Hall C"]
    assert sorted(sees("meera")) == [FORM, "Your exam is now in Hall C"]
    assert paid(last, "id\nkabir\n")["paid"] == ["Kabir"]  # Still open in the version before.


def test_an_open_task_stays_when_only_the_hall_changes():
    first = approved()
    before = task("asha", FORM)["id"]
    approved(first["id"], {**WITH_FORM, "deadline": EARLIER}, hall=fact("Hall B", "Venue: Hall B"))
    assert task("asha", FORM)["id"] == before
    assert sorted(sees("asha")) == [FORM, FEE, "Your exam is now in Hall B"]


def test_paying_after_the_newer_draft_was_made():
    first = approved()
    new = {**WITH_FORM, "deadline": EARLIER}
    later = form(first["id"], new, fee=fact(1500, "Exam fee: Rs 1,500"))
    assert paid(later, "id\nasha\n")["paid"] == ["Asha"]  # The page can show either version.
    approve(later)
    assert sees("asha") == [FORM] and sees("kabir") == [FORM, FEE]
    assert "The exam fee was ₹1,200 before." in task("kabir", FEE)["detail"]


def test_a_student_who_no_longer_has_the_exam_loses_both():
    first = approved()
    approved(first["id"], {**WITH_FORM, "deadline": EARLIER}, branches=fact(["Computer", "IT", "Electronics"], "For: Computer, IT, Electronics"))
    assert sees("kabir") == ["You no longer have the Mathematics exam"]
    assert sees("asha") == [FORM, FEE]


# Their own copy


@pytest.fixture
def saved_readings(monkeypatch):
    monkeypatch.setattr(ai, "PROVIDERS", [])


def test_the_samples_and_a_students_own_copy(saved_readings):
    own = client.post("/api/students/asha/notices", files=pair("exam_form")).json()
    assert [change["field"] for change in own["changes"]] == ["deadline"]
    approve(own)
    assert finish("asha", FORM)["status"] == "done"
    assert finish("asha", FEE)["status"] == "done"  # Only their own note. It never counts for the office.
    office = client.post("/api/revisions", files=pair("exam_form")).json()
    approve(office)
    statuses = {item["title"]: item["status"] for item in store.load(office["id"])["tasks"] if item["student_id"] == "asha"}
    assert statuses == {FORM: "done", FEE: "todo"}
    assert sees("asha") == [FEE]
    assert sees("rohan") == []


# What already worked for tasks with a date


def test_stuck_reminder_and_email(monkeypatch):
    monkeypatch.setenv("DEMO_NOW", "2027-01-14T18:00:00+05:30")
    monkeypatch.setenv("BREVO_API_KEY", "a-test-key")
    monkeypatch.setenv("EMAIL_FROM", "office@example.com")
    monkeypatch.setenv("STUDENT_EMAILS", "asha:asha@example.com")
    outbox = []
    monkeypatch.setattr(messages, "_post", lambda address, name, subject, body: outbox.append((subject, body)))
    revision = approved()
    messages.send_all()
    assert len(outbox) == 1 and FORM in outbox[0][1] and FEE in outbox[0][1] and "15 January, 5:00 PM" in outbox[0][1]
    paid(revision, "id\nasha\n")
    result = client.post(f"/api/revisions/{revision['id']}/reminders").json()
    assert "Asha" in str(result) and task("asha", FORM)["reminded_by"] == "office"
    messages.send_all()
    assert len(outbox) == 2 and FORM in outbox[1][1] and FEE not in outbox[1][1]


# Questions, reports, languages and the line of the notice


def test_the_student_can_ask(monkeypatch):
    monkeypatch.setattr(ai, "PROVIDERS", [])
    approved()

    def ask(question):
        reply = client.post("/api/students/asha/ask", json={"question": question})
        assert reply.status_code == 200, reply.text
        return reply.json()["blocks"]

    assert any(block.get("field") == "fee" and block["new"] == 1200 for block in ask("What is the exam fee?"))
    assert any(block.get("field") == "deadline" and block["new"] == EARLIER["value"] for block in ask("When is the form deadline?"))
    blocks = {block["title"]: block for block in ask("I have paid")}
    assert blocks[FORM]["can_finish"] and not blocks[FEE]["can_finish"] and blocks[FEE]["confirmed_by"] == "office"


def test_a_report_shows_both_details():
    revision = approved()
    finish("asha", FORM)
    body = {"revision_id": revision["id"], "kind": "other", "text": "I am not sure."}
    report = client.post("/api/students/asha/reports", json=body).json()
    shown = {item["field"]: item["value"] for item in report["checks"]}
    assert shown["deadline"] == EARLIER["value"] and shown["fee"] == 1200
    assert "finished" not in report["reason"]  # The fee is still open.


@both
def test_every_text_has_a_translation(language):
    new = {"deadline": EARLIER, "fee": fact(1500, "Exam fee: Rs 1,500"), "hall": fact("Hall B", "Venue: Hall B")}
    unknown = {"deadline": unclear(), "fee": unclear("")}
    confirmed = form(**unknown)
    reply_to(confirmed, "q_deadline", "2027-01-15T17:00")
    reply_to(confirmed, "q_fee", "1500")
    revisions = [form(), form(**new), form(**unknown), store.load(confirmed["id"]), form(old=EXAM, **{k: WITH_FORM[k] for k in ("deadline", "fee")})]
    texts = {"Only the office can mark the fee as paid.", "Please give the exam fee in whole rupees, for example 1200."}
    for revision in revisions:
        texts |= {item["reason"] for item in revision["outcomes"]} | {item["text"] for item in revision["questions"]}
        texts |= {text for item in revision["tasks"] for text in (item["title"], item["detail"])}
    assert len(texts) > 15
    for text in texts:
        check(text, language)


@pytest.mark.parametrize(
    "line, fee, right",
    [
        ("Exam fee: Rs 1,200", 1200, True),
        ("Exam fee: Rs. 1200/-", 1200, True),
        ("Pay ₹1,200 by 15 January 2027, 5:00 PM.", 1200, True),
        ("Fee 1200, last date 15 January 2027, 5:00 PM", 1200, True),
        ("Fee 1200, last date 15 January 2027, 5:00 PM", 2027, False),
        ("Exam fee: Rs 1,200", 200, False),
        ("Fee Rs 1,200, with a late fee of Rs 200", 1200, False),  # Two amounts, so a person decides.
    ],
)
def test_the_fee_must_be_in_the_line(line, fee, right):
    assert in_line.is_in_line(line, "fee", fee) is right
