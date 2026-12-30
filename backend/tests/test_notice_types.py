import copy

import pytest
from test_upload import client, fields, pdf

import ai
import reader
import store
import upload as upload_code

EXAM = {
    "subject": ("Mathematics", "Subject: Mathematics"),
    "exam_time": ("2027-01-18T10:00:00+05:30", "Exam: 18 January 2027, 10:00 AM"),
    "hall": ("Hall A", "Venue: Hall A"),
    "branches": (["Computer"], "For: Computer"),
    "reporting_time": ("09:30", "Report by 9:30 AM."),
}


def check(field, value, quote):
    return reader.check_field(field, {"value": value, "quote": quote, "vague": False}, reader.Notice([quote]))["value"]


@pytest.mark.parametrize("quote", ["Income below Rs 2,50,000 a year", "Limit: 250000", "Income up to 2.5 lakh", "Up to Rs. 2.5 LPA"])
def test_income_in_the_usual_forms(quote):
    assert check("max_income", 250000, quote) == 250000


@pytest.mark.parametrize(
    "field,value,quote",
    [
        ("max_income", 300000, "Income below Rs 25,000 a month"),  # The AI multiplied by 12.
        ("max_income", 0, "Income limit: 0"),
        ("deadline", "2027-01-20T23:59:00+05:30", "Submit by 20 January."),  # The AI made up a time.
        ("exam_time", "2027-01-18T10:00:00+05:30", "Exam: 18 January 2027, in the morning"),
        ("hall", "Hall B", "Venue: Hall A"),
        ("subject", "Physics", "Subject: Mathematics"),
    ],
)
def test_a_value_the_line_does_not_say_is_thrown_away(field, value, quote):
    assert check(field, value, quote) is None


def test_noon_and_midnight_are_times():
    assert check("exam_time", "2027-01-18T12:00:00+05:30", "Exam: 18 January, 12 noon")
    assert check("deadline", "2027-01-18T23:59:00+05:30", "Submit by midnight on 18 January")


def upload(monkeypatch, old, new):
    """`old` and `new` are (type, fields) as the AI would return them."""

    def answer(prompt, **kwargs):
        notice_type, found = old if "OLDNOTICE" in prompt else new
        return {"notice_type": notice_type, "notice_date": "2027-01-05", "title": None, "fields": found}

    monkeypatch.setattr(ai, "ask_json", answer)
    files = {}
    for side, (_, found) in (("old", old), ("new", new)):
        lines = [f["quote"] for f in found.values() if f]
        files[f"{side}_file"] = (f"{side}.pdf", pdf(f"{side.upper()}NOTICE", "Date 2027-01-05", *lines), "application/pdf")
    return client.post("/api/revisions", files=files)


def exam(**changed):
    return "exam", {name: {"value": v, "quote": q, "vague": False} for name, (v, q) in {**EXAM, **changed}.items()}


def test_an_exam_never_goes_through_the_placement_rules(monkeypatch):
    revision = upload(monkeypatch, exam(), exam(hall=("Hall B", "Venue: Hall B"))).json()
    assert (revision["notice_type"], revision["title"]) == ("exam", "Exam notice")
    assert [c["id"] for c in revision["changes"]] == ["c_hall"]
    assert {item["outcome"] for item in revision["outcomes"]} <= {"new_task", "not_affected", "office_must_decide"}


def test_a_different_subject_is_always_asked_about(monkeypatch):
    revision = upload(monkeypatch, exam(), exam(subject=("Physics", "Subject: Physics"))).json()
    (change,) = revision["changes"]
    assert (change["field"], change["vague"], change["status"]) == ("subject", True, "needs_answer")
    same = exam(subject=("MATHEMATICS", "Subject: MATHEMATICS"), hall=("Hall C", "Venue: Hall C"))
    assert [c["field"] for c in upload(monkeypatch, exam(), same).json()["changes"]] == ["hall"]


def test_clear_messages_for_mixed_and_unknown_types(monkeypatch):
    mixed = upload(monkeypatch, ("placement", copy.deepcopy(fields("old"))), exam())
    assert mixed.status_code == 400 and "Please check the files" in mixed.json()["detail"]
    unknown = upload(monkeypatch, (None, {}), exam())
    assert unknown.status_code == 400 and "could not tell" in unknown.json()["detail"]


def test_a_saved_notice_without_a_type_is_a_placement_notice():
    """Our sample has no type. Answering a question on it runs these steps again."""
    revision = store.load("rev1")
    assert "notice_type" not in revision
    revision["outcomes"] = []
    assert len(upload_code.run_office_steps(revision)["outcomes"]) == 4
