"""Scholarship and exam notices: the rules, the questions, the tasks and the repair.

The first tests upload the PDFs in samples/. The AI's answer is written by hand here,
but the app checks every line of it against the real PDF.
"""

import copy
import json

import pytest
from fastapi.testclient import TestClient

import ai
import compare
import main
import store
import upload

client = TestClient(main.app)
PEOPLE = {student["id"]: student for student in json.loads((store.SAMPLES / "students.json").read_text(encoding="utf-8"))}
EXTRA = json.loads((store.SAMPLES / "extra_students.json").read_text(encoding="utf-8"))


def fact(value, quote="A line in the notice.", vague=False):
    return {"value": value, "page": 1, "quote": quote, "vague": vague}


def unclear(quote="We will tell you later."):
    return fact(None, quote, vague=True)


SCHOLARSHIP = {
    "deadline": fact("2027-01-20T17:00:00+05:30", "Applicants must submit an income certificate by 20 January, 5:00 PM."),
    "documents": fact(["income certificate"], "Applicants must submit an income certificate by 20 January, 5:00 PM."),
    "branches": fact(["Computer", "IT", "Electronics"], "Open to: Computer, IT, Electronics"),
    "min_cgpa": fact(7.0, "Minimum CGPA: 7.0"),
    "max_income": fact(300000, "Family income must not be above Rs 3,00,000 a year."),
}
NEW_SCHOLARSHIP = {
    "deadline": fact("2027-01-15T17:00:00+05:30", "Submit everything by 15 January, 5:00 PM."),
    "documents": fact(
        ["income certificate", "semester 5 marksheet"],
        "Applicants must submit an income certificate and semester 5 marksheet.",
    ),
    "branches": fact(["Computer", "IT", "Electronics", "Mechanical"], "Open to: Computer, IT, Electronics, Mechanical"),
    "min_cgpa": fact(7.0, "Minimum CGPA: 7.0"),
    "max_income": fact(250000, "Family income must not be above Rs 2,50,000 a year."),
}
EXAM = {
    "subject": fact("Mathematics", "Subject: Mathematics"),
    "exam_time": fact("2027-01-18T10:00:00+05:30", "Exam: 18 January 2027, 10:00 AM"),
    "hall": fact("Hall A", "Venue: Hall A"),
    "branches": fact(["Computer", "IT"], "For: Computer, IT"),
    "reporting_time": fact("09:30", "Report by 9:30 AM."),
}
NEW_EXAM = {
    "subject": fact("Mathematics", "Subject: Mathematics"),
    "exam_time": unclear("Exam: 18 January 2027, in the afternoon"),
    "hall": fact("Hall B", "Venue: Hall B"),
    "branches": fact(["Computer", "IT", "Electronics"], "For: Computer, IT, Electronics"),
    "reporting_time": fact("13:30", "Report by 1:30 PM."),
}


def upload_samples(monkeypatch, kind, old, new):
    def answer(prompt, **kwargs):
        fields, date = (new, "2027-01-05") if "This notice replaces our earlier notice" in prompt else (old, "2027-01-02")
        return {"notice_type": kind, "notice_date": date, "title": None, "fields": copy.deepcopy(fields)}

    monkeypatch.setattr(ai, "ask_json", answer)
    files = {}
    for side, number in (("old", 1), ("new", 2)):
        name = f"{kind}_v{number}.pdf"
        files[f"{side}_file"] = (name, (store.SAMPLES / name).read_bytes(), "application/pdf")
    reply = client.post("/api/revisions", files=files)
    assert reply.status_code == 200, reply.text
    return reply.json()


def notice(kind, old, new, previous=None, **more):
    """A published notice, without a PDF."""
    revision = {
        "id": store.next_id(), "status": "published", "previous_revision_id": previous, "file_key": "x",
        "notice_type": kind, "title": "Notice", "old_notice": {}, "new_notice": {},
        "changes": compare.find_changes(old, new, kind), "unchanged": compare.find_unchanged(old, new, kind),
        "fields": new, "questions": [], "outcomes": [], "tasks": [], **more,
    }  # fmt: skip
    return store.save(upload.run_office_steps(revision))


def scholarship(**new):
    return notice("scholarship", SCHOLARSHIP, {**SCHOLARSHIP, **new})


def exam(previous=None, old=EXAM, **new):
    return notice("exam", old, {**old, **new}, previous)


def reply_to(revision, question_id, value, code=200):
    reply = client.post(f"/api/revisions/{revision['id']}/questions/{question_id}", json={"answer": value})
    assert reply.status_code == code, reply.text
    return reply.json()


def approve(revision, *fields):
    ids = [f"c_{field}" for field in fields] or [change["id"] for change in revision["changes"]]
    reply = client.post(f"/api/revisions/{revision['id']}/approve", json={"change_ids": ids})
    assert reply.status_code == 200, reply.text
    return reply.json()


def outcomes(revision):
    return {item["student_id"]: item["outcome"] for item in store.load(revision["id"])["outcomes"]}


def reason(revision, name):
    return next(item["reason"] for item in store.load(revision["id"])["outcomes"] if item["student_id"] == name)


def asks(revision):
    return {question["id"]: question["text"] for question in store.load(revision["id"])["questions"]}


def sees(name):
    """The titles on this student's page, without the finished ones."""
    return [task["title"] for task in client.get(f"/api/students/{name}/tasks").json() if task["status"] == "todo"]


def task(name, title):
    return next(item for item in client.get(f"/api/students/{name}/tasks").json() if item["title"] == title)


# The scholarship PDFs


def test_scholarship_from_upload_to_tasks(monkeypatch):
    revision = upload_samples(monkeypatch, "scholarship", SCHOLARSHIP, NEW_SCHOLARSHIP)
    assert [change["field"] for change in revision["changes"]] == ["deadline", "documents", "branches", "max_income"]
    assert not any(change["vague"] for change in revision["changes"])  # Every line was found in the PDF.
    assert outcomes(revision) == {
        "asha": "new_task",
        "rohan": "office_must_decide",
        "meera": "no_longer_eligible",
        "kabir": "newly_eligible",
    }
    assert asks(revision) == {"q_max_income": "Does the new income limit apply to students who have already applied?"}

    reply_to(revision, "q_max_income", "yes")
    assert [sees(name) for name in PEOPLE] == [[], [], [], []]  # Nothing before the office approves.
    approve(revision)
    assert sees("asha") == ["Upload your semester 5 marksheet"]
    assert sees("rohan") == sees("meera") == ["You are no longer eligible for the scholarship"]
    assert sees("kabir") == ["Apply for the scholarship"]

    kabir = task("kabir", "Apply for the scholarship")
    assert kabir["detail"] == "Mechanical students can now apply. Submit your income certificate and semester 5 marksheet."
    assert kabir["due"] == "2027-01-15T17:00:00+05:30"
    assert kabir["quote"] == "Open to: Computer, IT, Electronics, Mechanical"
    assert task("asha", "Upload your semester 5 marksheet")["detail"] == (
        "You have already applied, but the scholarship now needs one more document. The deadline is also 5 days earlier."
    )
    assert task("rohan", "You are no longer eligible for the scholarship")["detail"] == (
        "The family income limit is now ₹2,50,000 a year, and yours is above it. "
        "The office confirmed that this also applies to students who have already applied."
    )


def test_the_office_can_keep_students_who_applied():
    revision = scholarship(max_income=fact(250000))
    reply_to(revision, "q_max_income", "no")
    approve(revision)
    assert outcomes(revision)["rohan"] == "not_affected"
    assert sees("rohan") == []
    assert sees("meera") == ["You are no longer eligible for the scholarship"]  # Meera has not applied, so the new limit always counts.


def test_applying_for_the_placement_drive_is_not_applying_for_a_scholarship(monkeypatch):
    students = copy.deepcopy(list(PEOPLE.values()))
    asha = students[0]
    asha["scholarship"] = {"applied": False, "submitted": []}
    monkeypatch.setattr(store, "load_students", lambda: copy.deepcopy(students))
    revision = scholarship(documents=NEW_SCHOLARSHIP["documents"])
    assert asha["applied"] and "Can still apply" in reason(revision, "asha")
    approve(revision)
    assert sees("asha") == ["Apply for the scholarship"]


def test_income_exactly_at_the_limit_is_allowed():
    revision = scholarship(max_income=fact(260000))
    assert outcomes(revision)["meera"] == "not_affected"
    assert outcomes(scholarship(max_income=fact(259999)))["meera"] == "no_longer_eligible"


def test_a_higher_income_limit_lets_students_in(monkeypatch):
    monkeypatch.setattr(store, "load_students", lambda: [student for student in copy.deepcopy(EXTRA) if student["id"] == "isha"])
    revision = scholarship(max_income=fact(400000))
    assert outcomes(revision) == {"isha": "newly_eligible"}
    assert reason(revision, "isha").startswith("Family income is within the new limit of ₹4,00,000 a year")


def test_nobody_sees_a_familys_income():
    """The office and the student only need to know which side of the limit it is on."""
    revision = scholarship(max_income=fact(100000))
    text = json.dumps([revision["outcomes"], revision["tasks"], revision["questions"]], ensure_ascii=False)
    for student in PEOPLE.values():
        amount = student["family_income"]
        assert str(amount) not in text and f"{amount // 100000},{amount % 100000 // 1000:02d},000" not in text
    assert set(client.get("/api/students").json()[0]) == {"id", "name"}


@pytest.mark.parametrize("answer", ["2.5", "25", "abc", "", "-250000", "nan", "inf"])
def test_an_income_limit_must_be_the_full_amount(answer):
    revision = scholarship(max_income=unclear("Family income must be low."))
    waiting = [name for name, outcome in outcomes(revision).items() if outcome == "office_must_decide"]
    assert waiting == ["asha", "rohan", "meera"]  # Kabir's branch is not on the list, so no limit can change that.
    reply_to(revision, "q_max_income_value", answer, code=400)


def test_an_unclear_income_limit():
    revision = scholarship(max_income=unclear("Family income must be low."))
    assert asks(revision)["q_max_income_value"] == (
        "The first notice said ₹3,00,000 a year. The new one says “Family income must be low”. "
        "What is the new limit, in rupees a year?"
    )
    saved = reply_to(revision, "q_max_income_value", "2,50,000")
    assert saved["changes"][0]["resolved_value"] == 250000
    assert "q_max_income" in asks(revision)  # Now we know that it could remove Rohan.
    assert outcomes(revision)["meera"] == "no_longer_eligible"


def test_a_third_scholarship_notice_repairs_the_tasks():
    second = notice("scholarship", SCHOLARSHIP, NEW_SCHOLARSHIP)
    reply_to(second, "q_max_income", "yes")
    approve(second)
    client.post(f"/api/tasks/{task('asha', 'Upload your semester 5 marksheet')['id']}/done")
    newest = {**NEW_SCHOLARSHIP, "max_income": fact(300000), "documents": fact(["income certificate", "bank passbook"])}
    approve(notice("scholarship", NEW_SCHOLARSHIP, newest, second["id"]))
    assert sees("rohan") == ["Upload your bank passbook"]
    assert task("rohan", "Upload your bank passbook")["detail"].startswith("The family income limit has changed again")
    assert sees("asha") == ["Upload your bank passbook"]
    assert sees("meera") == sees("kabir") == ["Apply for the scholarship"]


def test_back_in_with_nothing_missing():
    second = scholarship(max_income=fact(250000))
    reply_to(second, "q_max_income", "yes")
    approve(second)
    approve(notice("scholarship", second["fields"], SCHOLARSHIP, second["id"]))
    assert sees("rohan") == ["You are eligible for the scholarship again"]


# The exam PDFs


def test_exam_from_upload_to_tasks(monkeypatch):
    revision = upload_samples(monkeypatch, "exam", EXAM, NEW_EXAM)
    assert [(c["field"], c["vague"]) for c in revision["changes"]] == [
        ("exam_time", True), ("hall", False), ("branches", False), ("reporting_time", False),
    ]  # fmt: skip
    assert outcomes(revision) == {
        "asha": "new_task", "rohan": "not_affected", "meera": "new_task", "kabir": "not_affected",
    }  # fmt: skip
    assert reason(revision, "asha") == (
        "Takes Mathematics, and the hall and reporting time have changed. The exam time is not clear yet."
    )
    assert reason(revision, "rohan") == "Does not take Mathematics."
    assert reason(revision, "meera") == "Takes Mathematics, and Electronics is now included."
    assert reason(revision, "kabir") == "Mechanical is not included in either version."
    assert asks(revision) == {
        "q_exam_time": "The first notice said 18 January, 10:00 AM. The new one says "
        "“Exam: 18 January 2027, in the afternoon”. When does the exam start?"
    }

    approve(revision, "hall", "reporting_time")
    assert sees("asha") == ["Your exam is now in Hall B", "Report at 1:30 PM"]
    assert sees("meera") == []  # First the office must approve that Electronics is included.

    reply_to(revision, "q_exam_time", "2027-01-18T14:00")
    approve(revision, "exam_time", "branches")
    assert sees("asha") == ["Your exam is now on 18 January, 2:00 PM", "Your exam is now in Hall B", "Report at 1:30 PM"]
    assert sees("meera") == [
        "You now have the Mathematics exam", "Your exam is on 18 January, 2:00 PM", "Your exam is in Hall B", "Report at 1:30 PM",
    ]  # fmt: skip
    assert sees("rohan") == sees("kabir") == []
    hall = task("asha", "Your exam is now in Hall B")
    assert (hall["kind"], hall["page"], hall["quote"]) == ("info", 1, "Venue: Hall B")
    assert hall["detail"] == "This is about your Mathematics exam. The hall was Hall A before."


def test_a_new_student_hears_every_fact_with_its_own_line():
    """Meera never got the old notice, so an unchanged hall is news too."""
    revision = exam(branches=NEW_EXAM["branches"])
    assert outcomes(revision)["asha"] == "not_affected"
    approve(revision)
    assert sees("meera") == [
        "You now have the Mathematics exam", "Your exam is on 18 January, 10:00 AM", "Your exam is in Hall A", "Report at 9:30 AM",
    ]  # fmt: skip
    assert task("meera", "Your exam is in Hall A")["quote"] == "Venue: Hall A"


def test_a_student_whose_branch_is_removed_is_told():
    revision = exam(branches=fact(["IT"]))
    assert outcomes(revision) == {"asha": "new_task", "rohan": "not_affected", "meera": "not_affected", "kabir": "not_affected"}
    assert reason(revision, "asha") == "Had this exam, but Computer is no longer included."
    approve(revision)
    assert sees("asha") == ["You no longer have the Mathematics exam"]


def test_two_different_exams_give_nobody_a_task():
    revision = exam(subject=fact("Statistics"), hall=fact("Hall B"))
    assert asks(revision) == {
        "q_subject": "The first notice is about Mathematics, and the new one is about Statistics. "
        "Are both notices about the same exam?"
    }
    assert outcomes(revision)["asha"] == outcomes(revision)["rohan"] == "office_must_decide"
    assert revision["tasks"] == []
    approve(reply_to(revision, "q_subject", "no"))
    assert set(outcomes(revision).values()) == {"not_affected"}
    assert "two different exams" in reason(revision, "asha")
    assert [sees(name) for name in PEOPLE] == [[], [], [], []]


def test_the_same_exam_with_another_subject():
    revision = exam(subject=fact("Statistics"), hall=fact("Hall B"))
    reply_to(revision, "q_subject", "yes")
    approve(revision, "hall")
    assert sees("rohan") == []  # The hall alone is not enough: the subject decided this.
    approve(revision, "subject")
    assert sees("asha") == ["You no longer have the Mathematics exam"]
    assert sees("rohan")[0] == "You now have the Statistics exam" and "Your exam is in Hall B" in sees("rohan")


def test_a_student_who_takes_both_subjects():
    revision = exam(subject=fact("Operating Systems"))
    approve(reply_to(revision, "q_subject", "yes"))
    assert sees("asha") == ["Your exam is now about Operating Systems"]


def test_an_unclear_subject():
    revision = exam(subject=unclear(), hall=fact("Hall B"))
    assert outcomes(revision)["asha"] == "office_must_decide"
    message = reply_to(revision, "q_subject_value", "Mathmatics", code=400)["detail"]
    assert "We do not know the subject “Mathmatics”" in message and "Statistics" in message
    # The same subject as before: nothing more to ask.
    reply_to(revision, "q_subject_value", "mathematics")
    assert set(asks(revision)) == {"q_subject_value"}
    approve(revision)
    assert sees("asha") == ["Your exam is now in Hall B"]


def test_a_changed_subject_answer_asks_about_the_exam_again():
    revision = exam(subject=unclear())
    reply_to(revision, "q_subject_value", "Statistics")
    reply_to(revision, "q_subject", "yes")
    saved = reply_to(revision, "q_subject_value", "Operating Systems")
    assert next(q for q in saved["questions"] if q["id"] == "q_subject")["answer"] is None
    assert saved["changes"][0]["status"] == "needs_answer"


def test_an_old_notice_without_a_subject_is_not_about_all_subjects():
    old = {**EXAM, "subject": None}
    revision = notice("exam", old, EXAM)
    assert "does not give a clear subject" in asks(revision)["q_subject"]
    reply_to(revision, "q_subject", "yes")
    assert outcomes(revision)["rohan"] == "not_affected"  # Not "you no longer have this exam".


def test_unclear_branches_and_hall():
    revision = exam(branches=unclear("For some branches"), hall=unclear("Hall A for Computer, Hall B for IT"))
    assert asks(revision)["q_branches_value"].endswith("Which branches have this exam?")
    assert outcomes(revision) == {
        "asha": "office_must_decide", "rohan": "not_affected", "meera": "office_must_decide", "kabir": "office_must_decide",
    }  # fmt: skip
    reply_to(revision, "q_branches_value", "computer, it")
    reply_to(revision, "q_hall", "   ", code=400)
    saved = reply_to(revision, "q_hall", " Hall A for Computer,  Hall B for IT ")
    hall = next(change for change in saved["changes"] if change["field"] == "hall")
    assert hall["resolved_value"] == "Hall A for Computer, Hall B for IT"  # Not a list.
    approve(revision)
    assert "the office confirmed this one" in task("asha", "Your exam is now in Hall A for Computer, Hall B for IT")["detail"]


def test_an_exam_never_asks_about_students_who_applied():
    """Asha applied for the placement drive and a scholarship. That says nothing about an exam."""
    revision = exam(branches=fact(["IT"]))
    assert revision["questions"] == []
    assert "applied" not in json.dumps([revision["outcomes"], revision["tasks"]])


def test_a_student_who_uploads_an_exam_notice_decides():
    revision = notice("exam", EXAM, {**EXAM, "hall": unclear()}, owner="asha")
    assert set(outcomes(revision)) == {"asha"}
    reply_to(revision, "q_hall", "Hall C")
    assert reason(revision, "asha") == "Takes Mathematics, and the hall was confirmed by you."


# A third exam notice


def test_a_third_exam_notice_changes_only_its_own_fact():
    second = exam(hall=fact("Hall B"), reporting_time=fact("13:30"), branches=NEW_EXAM["branches"])
    approve(second)
    third = exam(second["id"], old=second["fields"], hall=fact("Hall C"))
    assert "Your exam is now in Hall B" in sees("asha")  # Until the office approves, the old task stays.
    approve(third)
    assert sorted(sees("asha")) == ["Report at 1:30 PM", "Your exam is now in Hall C"]
    assert sorted(sees("meera")) == [
        "Report at 1:30 PM", "You now have the Mathematics exam", "Your exam is now in Hall C", "Your exam is on 18 January, 10:00 AM",
    ]  # fmt: skip


def test_the_newest_exam_time_replaces_the_older_one():
    second = exam(exam_time=fact("2027-01-19T10:00:00+05:30"))
    approve(second)
    assert sees("asha") == ["Your exam is now on 19 January, 10:00 AM"]
    approve(exam(second["id"], old=second["fields"], exam_time=fact("2027-01-20T10:00:00+05:30")))
    assert sees("asha") == ["Your exam is now on 20 January, 10:00 AM"]


def test_out_and_back_in_again():
    second = exam(branches=fact(["IT"]))
    approve(second)
    third = exam(second["id"], old=second["fields"], branches=fact(["Computer", "IT"]), hall=fact("Hall B"))
    approve(third)
    assert sees("asha")[0] == "You now have the Mathematics exam" and len(sees("asha")) == 4
    fourth = exam(third["id"], old=third["fields"], branches=fact(["IT"]))
    approve(fourth)
    assert sees("asha") == ["You no longer have the Mathematics exam"]


def test_a_new_subject_replaces_the_old_name():
    second = exam(branches=NEW_EXAM["branches"])
    approve(second)
    third = exam(second["id"], old=second["fields"], subject=fact("Digital Circuits"))
    approve(reply_to(third, "q_subject", "yes"))
    assert "Your exam is now about Digital Circuits" in sees("meera")
    assert "You now have the Mathematics exam" not in sees("meera")


@pytest.mark.parametrize("language", ["en", "hi", "mr"])
def test_the_office_says_that_no_documents_are_needed(monkeypatch, language):
    """"none" means an empty list, so nobody has to upload a document with the name "none"."""

    def busy(*args, **kwargs):
        raise ai.AIError("limit")

    monkeypatch.setattr(ai, "ask_json", busy)
    revision = scholarship(documents=unclear(), branches=NEW_SCHOLARSHIP["branches"])
    assert reply_to(revision, "q_documents", "none")["questions"][0]["answer"] == "none"
    approve(revision)
    assert sees("asha") == []
    kabir = task("kabir", "Apply for the scholarship")
    assert "none" not in kabir["detail"] and "Submit" not in kabir["detail"]
    for name in PEOPLE:
        for page in ("home", "tasks", "reports"):
            assert client.get(f"/api/students/{name}/{page}", headers={"Accept-Language": language}).status_code == 200
        asked = client.post(f"/api/students/{name}/ask", json={"question": "Which documents do I need?"})
        assert asked.status_code == 200, asked.text
