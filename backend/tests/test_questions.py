import json

import pytest

import store
from questions import BadAnswer, NotAllowed, add_questions, save_answer

STUDENTS = store.demo_students()


@pytest.fixture
def revision():
    fresh = json.loads((store.SAMPLES / "revision.json").read_text(encoding="utf-8"))
    fresh["questions"] = []
    return fresh


def change(revision, field):
    return next(c for c in revision["changes"] if c["field"] == field)


def question(revision, question_id):
    return next(q for q in revision["questions"] if q["id"] == question_id)


def ids(revision):
    return [q["id"] for q in add_questions(revision, STUDENTS)["questions"]]


def make_vague(revision, field, quote="To be announced", page=1):
    change(revision, field).update(vague=True, new={"value": None, "page": page, "quote": quote})


def test_the_sample_gets_its_two_questions_and_statuses(revision):
    sample = json.loads((store.SAMPLES / "revision.json").read_text(encoding="utf-8"))
    for item in revision["changes"]:
        item["status"] = "clear"
    assert add_questions(revision, STUDENTS) == sample


def test_no_question_when_nobody_who_applied_is_affected(revision):
    others = [s for s in STUDENTS if s["id"] != "rohan"]
    assert [q["id"] for q in add_questions(revision, others)["questions"]] == ["q_reporting_time"]
    assert change(revision, "min_cgpa")["status"] == "clear"


def test_a_removed_branch_is_asked_about(revision):
    change(revision, "branches")["new"]["value"] = ["IT", "Electronics"]
    assert "q_branches" in ids(revision)
    assert change(revision, "branches")["status"] == "needs_answer"


def test_a_vague_cgpa_asks_for_the_number_first_and_then_who_it_applies_to(revision):
    make_vague(revision, "min_cgpa")
    assert ids(revision) == ["q_min_cgpa_value", "q_reporting_time"]
    save_answer(revision, question(revision, "q_min_cgpa_value"), 7.5)
    assert ids(revision) == ["q_min_cgpa_value", "q_min_cgpa", "q_reporting_time"]
    assert change(revision, "min_cgpa")["status"] == "needs_answer"  # One of the two is still open.
    save_answer(revision, question(revision, "q_min_cgpa"), "no")
    add_questions(revision, STUDENTS)
    assert change(revision, "min_cgpa")["status"] == "clear"


def test_a_number_that_removes_nobody_needs_no_second_question(revision):
    make_vague(revision, "min_cgpa")
    add_questions(revision, STUDENTS)
    save_answer(revision, question(revision, "q_min_cgpa_value"), "7")
    assert "q_min_cgpa" not in ids(revision)
    assert change(revision, "min_cgpa")["status"] == "clear"


def test_a_new_number_forgets_the_old_yes_or_no(revision):
    make_vague(revision, "min_cgpa")
    for question_id, answer in (("q_min_cgpa_value", 7.5), ("q_min_cgpa", "yes"), ("q_min_cgpa_value", 9)):
        add_questions(revision, STUDENTS)
        save_answer(revision, question(revision, question_id), answer)
    add_questions(revision, STUDENTS)
    assert question(revision, "q_min_cgpa")["answer"] is None
    assert change(revision, "min_cgpa")["status"] == "needs_answer"


def test_a_yes_or_no_never_changes_the_value(revision):
    add_questions(revision, STUDENTS)
    save_answer(revision, question(revision, "q_min_cgpa"), "yes")
    assert change(revision, "min_cgpa")["resolved_value"] is None


@pytest.mark.parametrize(
    "field,typed,saved,value",
    [
        ("reporting_time", "10:00", "10:00", "10:00"),
        ("reporting_time", "9:05", "09:05", "09:05"),
        ("deadline", "2027-01-10T17:00", "2027-01-10T17:00:00+05:30", "2027-01-10T17:00:00+05:30"),
        ("deadline", "2027-01-10T11:30:00Z", "2027-01-10T17:00:00+05:30", "2027-01-10T17:00:00+05:30"),
        ("min_cgpa", "7.5", 7.5, 7.5),
        ("documents", "Resume,  semester 5  marksheet, resume,", "resume, semester 5 marksheet", ["resume", "semester 5 marksheet"]),
        ("documents", "None", "none", []),
        ("branches", "computer, it", "Computer, IT", ["Computer", "IT"]),
    ],
)
def test_answers_are_saved_in_the_same_type_as_the_value(revision, field, typed, saved, value):
    make_vague(revision, field)
    add_questions(revision, STUDENTS)
    asked = next(q for q in revision["questions"] if q["change_id"] == f"c_{field}")
    save_answer(revision, asked, typed)
    assert asked["answer"] == saved and change(revision, field)["resolved_value"] == value
    assert change(revision, field)["new"]["value"] is None  # We can still show what the notice said.


@pytest.mark.parametrize(
    "field,typed",
    [
        ("reporting_time", "in the morning"),
        ("reporting_time", "25:00"),
        ("deadline", "2027-01-10"),  # No time. We never guess one.
        ("deadline", "soon"),
        ("min_cgpa", "75"),
        ("min_cgpa", "nan"),
        ("min_cgpa", "high"),
        ("documents", " , "),
        ("branches", "Computer, Electroncs"),
    ],
)
def test_bad_answers_are_refused_and_change_nothing(revision, field, typed):
    make_vague(revision, field)
    add_questions(revision, STUDENTS)
    before = json.dumps(revision)
    with pytest.raises(BadAnswer):
        save_answer(revision, next(q for q in revision["questions"] if q["change_id"] == f"c_{field}"), typed)
    assert json.dumps(revision) == before


def test_only_yes_or_no_is_accepted(revision):
    add_questions(revision, STUDENTS)
    with pytest.raises(BadAnswer):
        save_answer(revision, question(revision, "q_min_cgpa"), "maybe")


def test_an_approved_change_keeps_its_answer(revision):
    add_questions(revision, STUDENTS)
    change(revision, "min_cgpa")["status"] = "approved"
    with pytest.raises(NotAllowed):
        save_answer(revision, question(revision, "q_min_cgpa"), "yes")
    add_questions(revision, STUDENTS)
    assert change(revision, "min_cgpa")["status"] == "approved"


def test_the_question_says_when_the_line_is_missing_or_was_not_found(revision):
    make_vague(revision, "deadline", quote="", page=None)
    make_vague(revision, "documents", quote="Bring a passport", page=None)  # The AI made this line up.
    texts = {q["change_id"]: q["text"] for q in add_questions(revision, STUDENTS)["questions"]}
    assert texts["c_deadline"] == (
        "The first notice said 14 January, 5:00 PM. The new one does not mention the deadline. What is the new deadline?"
    )
    assert "passport" not in texts["c_documents"]
