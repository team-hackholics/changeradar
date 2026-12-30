"""A value from the AI must be in the line it quoted. If not, the field becomes unclear."""

import json
from datetime import date

import pytest

import ai
import reader
from in_line import dates_in, full_sentences, times_in

NOTICE_DATE = date(2027, 1, 5)


def value(field, found, quote):
    checked = reader.check_field(field, {"value": found, "quote": quote, "vague": False}, reader.Notice([quote]), NOTICE_DATE)
    assert checked["vague"] == (checked["value"] is None)
    return checked["value"]


@pytest.mark.parametrize(
    "field,found,quote",
    [
        ("min_cgpa", 6.0, "Minimum CGPA: 7.5"),
        ("deadline", "2027-01-11T17:00:00+05:30", "Submit by 10 January, 5:00 PM."),  # Day
        ("deadline", "2027-02-10T17:00:00+05:30", "Submit by 10 January, 5:00 PM."),  # Month
        ("deadline", "2028-01-10T17:00:00+05:30", "Submit by 10 January 2027, 5:00 PM."),  # Year
        ("deadline", "2028-02-10T17:00:00+05:30", "Submit by 10 February, 5:00 PM."),  # Year not written
        ("deadline", "2027-05-01T17:00:00+05:30", "Submit by 05/01/2027, 5 PM"),  # American order
        ("deadline", "2027-01-10T18:00:00+05:30", "Submit by 10 January, 5:00 PM."),  # Hour
        ("reporting_time", "09:00", "Reporting time: 9:30 AM"),
        ("reporting_time", "21:30", "Reporting time: 9:30 AM"),
        ("reporting_time", "17:00", "Reporting time: 5:00"),  # Nobody wrote PM.
        ("documents", ["resume", "aadhaar card"], "Applicants must submit a resume."),
        ("branches", ["Computer", "IT"], "Open to: Computer"),
        ("branches", ["Computer"], "Open to: Computer, IT"),  # One was left out.
    ],
)
def test_a_value_that_does_not_match_its_line(field, found, quote):
    assert value(field, found, quote) is None


@pytest.mark.parametrize("found", ["2027-01-12", "2027-01-12T00:00:00+05:30", "2027-01-12T12:00:00+05:30", "2027-01-12T17:00:00+05:30"])
@pytest.mark.parametrize("quote", ["Submit by 12 January.", "Submit by 5 or 12 January 2027."])
def test_a_deadline_without_a_time_is_unclear(found, quote):
    assert value("deadline", found, quote) is None


@pytest.mark.parametrize("found", ["2027-01-10T11:30:00Z", "2027-01-10T11:30:00+00:00", "2027-01-10T17:00:00+05:30", "2027-01-10T17:00:00"])
def test_utc_becomes_indian_time(found):
    assert value("deadline", found, "Submit by 10 January, 5:00 PM.") == "2027-01-10T17:00:00+05:30"


@pytest.mark.parametrize(
    "found,quote",
    [
        (["Computer Science"], "Open to: Computer Science"),
        (["Computer"], "Open to: Computer Science"),  # The AI shortened it.
        (["Computer", "IT"], "Open to: Computer Science and IT"),
        (["Electronics"], "Open to: Electronics and Telecommunication"),
        (["Civil"], "Open to: Civil"),
        (["IT"], "Please read it carefully."),
        (["Computer", "Electronics", "Mechanical"], "Open to all branches except IT"),
        (["Mechanical"], "Not open to Mechanical"),
    ],
)
def test_branches_we_are_not_sure_about(found, quote):
    assert value("branches", found, quote) is None


@pytest.mark.parametrize(
    "found,quote",
    [
        (["Computer"], "Open to: Computer only"),
        (["IT", "Computer"], "Eligible branches are IT and Computer."),
        (["Computer", "IT", "Mechanical"], "This year it is open to: Computer, IT, Mechanical"),
        (["Computer"], "OPEN TO COMPUTER ENGINEERING STUDENTS"),
        (["Computer", "IT", "Electronics", "Mechanical"], "Open to all branches"),
    ],
)
def test_normal_branch_lines_still_work(found, quote):
    assert value("branches", found, quote) == found


def test_dates_and_times_in_the_usual_forms():
    for text in ("5 January 2027", "5th Jan 2027", "January 5, 2027", "05/01/2027", "5-1-27", "05.01.2027", "2027-01-05", "5th of January, 2027"):
        assert (5, 1, 2027) in dates_in(text), text
    for text in ("5 PM", "5:00 pm", "5.00 P.M.", "17:00", "1700 hrs"):
        assert (17, 0) in times_in(text), text
    assert times_in("Report in the afternoon on 12 January") == set()
    assert times_in("12:30 AM") == {(0, 30)} and times_in("12 noon") == {(12, 0)}


def test_an_incomplete_ai_answer_is_not_saved(monkeypatch):
    answers = [json.dumps({"notice_date": "2027-01-05"}), json.dumps({"fields": {}})]
    monkeypatch.setattr(ai, "PROVIDERS", [("first", lambda prompt: answers.pop(0))])
    with pytest.raises(ai.AIError):
        ai.ask_json("the same notice", needs="fields")
    assert ai.ask_json("the same notice", needs="fields")["fields"] == {}  # Trying again works.


def test_the_backup_answers_if_the_first_one_is_incomplete(monkeypatch):
    monkeypatch.setattr(ai, "PROVIDERS", [("first", lambda p: "{}"), ("second", lambda p: '{"fields": {}}')])
    assert ai.ask_json("another notice", needs="fields")["_provider"] == "second"


@pytest.mark.parametrize(
    "field,found,quote,page",
    [
        ("min_cgpa", 7.0, "Minimum CGPA: 7", "Minimum CGPA: 7.5"),
        ("min_cgpa", 7.0, "Minimum CGPA: 7.", "Minimum CGPA: 7.5"),
        ("min_cgpa", 5.0, "5 CGPA or more", "7.5 CGPA or more"),
        ("deadline", "2027-01-05T17:00:00+05:30", "5 January, 5:00 PM", "Submit by 15 January, 5:00 PM."),
        ("deadline", "2027-01-10T05:00:00+05:30", "Submit by 10 January, 5:00", "Submit by 10 January, 5:00 PM."),
        ("deadline", "2027-01-10T05:00:00+05:30", "Submit by 10 January, 5:00", "Submit by 10 January, 5:00\nPM."),
        ("reporting_time", "01:30", "Report at 1:30", "Report at 1:30 PM"),
        ("branches", ["Computer"], "Open to: Computer", "Open to: Computer, IT"),
        ("branches", ["Computer"], "Open to: Computer,", "Open to: Computer,\nIT"),
        ("branches", ["Computer"], "Open to: Computer", "Open to: Computer Science"),
        ("max_income", 25000, "Income limit: Rs 25,000", "Income limit: Rs 25,000 a month"),
        ("max_income", 25000, "Income limit: Rs 25,000", "Income limit: Rs 25,000 a\nmonth"),
    ],
)
def test_a_line_that_the_ai_cut_short(field, found, quote, page):
    checked = reader.check_field(field, {"value": found, "quote": quote, "vague": False}, reader.Notice([page]), NOTICE_DATE)
    assert checked["vague"] and checked["value"] is None
    assert checked["quote"] == " ".join(page.split())  # The office sees the whole line.


@pytest.mark.parametrize(
    "field,found,quote,page",
    [
        ("min_cgpa", 7.0, "Minimum CGPA: 7.0", "Open to: Computer, IT\nMinimum CGPA: 7.0\nReporting time: 9:30 AM"),
        ("min_cgpa", 7.0, "Minimum CGPA: 7.0", "Minimum CGPA: 7.0. Last year it was 8.0."),
        ("branches", ["Computer"], "Open to: Computer.", "Open to: Computer. IT students can apply in March."),
        ("branches", ["Computer", "IT"], "Open to: Computer, IT", "Open to: Computer, IT\nMechanical workshop notice"),
        ("deadline", "2027-01-14T17:00:00+05:30", "resume by 14 January, 5:00 PM.", "Applicants must submit a\nresume by 14 January, 5:00 PM."),
    ],
)
def test_other_sentences_do_not_disturb_a_good_line(field, found, quote, page):
    checked = reader.check_field(field, {"value": found, "quote": quote, "vague": False}, reader.Notice([page]), NOTICE_DATE)
    assert checked == {"value": found, "page": 1, "quote": quote, "vague": False}


def test_every_place_with_the_same_words_is_checked():
    assert full_sentences("CGPA: 7", "CGPA: 7\nCGPA: 7.5") == ["CGPA: 7", "CGPA: 7.5"]


BOTH = "Applicants must submit a resume and semester 5 marksheet by 10 January, 5:00 PM."


@pytest.mark.parametrize(
    "found,quote",
    [
        (["resume"], BOTH),  # The backup AI really did this on the live site.
        (["resume"], "Applicants must submit a resume"),  # It is the same line on the page, cut short.
        (["semester 5 marksheet"], BOTH),
        (["resume"], "Submit a resume, ID card and photo."),
        (["resume", "semester 5 marksheet"], "Submit a resume, semester 5 marksheet and semester 6 marksheet."),
        (["resume"], "Submit a resume by 10 January, 5:00 PM, along with a bonafide letter."),
        (["resume", "marksheet"], "Submit a resume. A marksheet is not needed."),
    ],
)
def test_a_document_that_was_left_out_is_asked_about(found, quote):
    page = BOTH if quote in BOTH else quote
    got = reader.check_field("documents", {"value": found, "page": 1, "quote": quote, "vague": False}, reader.Notice([page]))
    assert got["vague"] and got["value"] is None


@pytest.mark.parametrize(
    "found,quote",
    [
        (["resume", "semester 5 marksheet"], BOTH),
        (["resume"], "Applicants must submit a resume by 14 January, 5:00 PM."),
        (["income certificate"], "Submit an income certificate by 20/01/2027, 5 PM."),
        (["resume", "id card"], "Documents required: Resume, ID Card"),
        (["resumes", "2 photographs"], "Eligible candidates should bring their resume and 2 photographs on or before Jan 12th, 2027."),
        (["address proof"], "Send your address proof to the placement cell before 5.30 p.m. on Monday, 4th January."),
    ],
)
def test_all_documents_are_there(found, quote):
    assert value("documents", found, quote) == found


def test_a_marksheet_is_not_a_month():
    assert dates_in(BOTH) == dates_in("10 January")
    assert dates_in("5 March") and dates_in("5 Mar.") and dates_in("Sept 5") and dates_in("5th september 2027")
    assert dates_in("10January") == dates_in("10 January")
