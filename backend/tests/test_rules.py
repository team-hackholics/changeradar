import copy
import json
from itertools import product

import pytest

import store
from rules import add_outcomes


def read(name):
    return json.loads((store.SAMPLES / name).read_text(encoding="utf-8"))


SAMPLE = read("revision.json")
STUDENTS = read("students.json")
EXTRA = read("extra_students.json")
EVERYONE = {student["id"]: student for student in STUDENTS + EXTRA}


@pytest.fixture
def revision():
    fresh = copy.deepcopy(SAMPLE)
    fresh["outcomes"] = []
    return fresh


def change(revision, field):
    return next(c for c in revision["changes"] if c["field"] == field)


def answer(revision, question_id, value):
    next(q for q in revision["questions"] if q["id"] == question_id)["answer"] = value


def keep_only(revision, *fields):
    """Make a notice where only these fields changed. The others keep their old value."""
    revision["unchanged"] = {c["field"]: c["old"]["value"] for c in revision["changes"] if c["field"] not in fields}
    revision["changes"] = [c for c in revision["changes"] if c["field"] in fields]


def result(revision, student):
    student = EVERYONE[student] if isinstance(student, str) else student
    return add_outcomes(revision, [student])["outcomes"][0]


def outcome(revision, student):
    return result(revision, student)["outcome"]


# The demo


def test_demo_students_match_the_sample_exactly(revision):
    assert add_outcomes(revision, STUDENTS) == SAMPLE


@pytest.mark.parametrize("student", EXTRA, ids=lambda s: s["id"])
def test_extra_students(revision, student):
    assert outcome(revision, student) == student["expected"]


def test_rohan_when_the_office_says_yes(revision):
    answer(revision, "q_min_cgpa", "yes")
    assert result(revision, "rohan") == {
        "student_id": "rohan",
        "outcome": "no_longer_eligible",
        "reason": "CGPA 7.2 is below the new minimum of 7.5, and the office said this also applies "
        "to students who have already applied.",
    }


def test_rohan_when_the_office_says_no(revision):
    answer(revision, "q_min_cgpa", "no")
    assert result(revision, "rohan") == {
        "student_id": "rohan",
        "outcome": "new_task",
        "reason": "Already applied, but the semester 5 marksheet is missing and the deadline is 4 days earlier. "
        "The office said the new rule does not apply to students who have already applied.",
    }


@pytest.mark.parametrize("reply", ["yes", "no"])
def test_the_cgpa_answer_changes_only_rohan(revision, reply):
    before = {o["student_id"]: o for o in add_outcomes(revision, list(EVERYONE.values()))["outcomes"]}
    answer(revision, "q_min_cgpa", reply)
    after = {o["student_id"]: o for o in add_outcomes(revision, list(EVERYONE.values()))["outcomes"]}
    assert [name for name in EVERYONE if before[name] != after[name]] == ["rohan"]


def test_the_reporting_time_answer_changes_no_outcome(revision):
    before = add_outcomes(copy.deepcopy(revision), list(EVERYONE.values()))["outcomes"]
    answer(revision, "q_reporting_time", "10:00")
    change(revision, "reporting_time")["resolved_value"] = "10:00"
    after = add_outcomes(revision, list(EVERYONE.values()))["outcomes"]
    assert [o["outcome"] for o in before] == [o["outcome"] for o in after]


# Vague lines


def make_cgpa_vague(revision, value=None):
    cgpa = change(revision, "min_cgpa")
    cgpa["vague"], cgpa["new"]["value"] = True, value
    revision["questions"] = [q for q in revision["questions"] if q["change_id"] != "c_min_cgpa"]


# 7.5 is the case where the AI gave a value, but its quote was not in the PDF.
@pytest.mark.parametrize("value", [None, 7.5])
def test_a_vague_cgpa_holds_only_students_it_could_change(revision, value):
    make_cgpa_vague(revision, value)
    for name in ("asha", "rohan", "meera", "dev"):
        assert result(revision, name)["outcome"] == "office_must_decide"
        assert result(revision, name)["reason"] == "The new minimum CGPA is not clear yet."
    assert outcome(revision, "kabir") == "not_affected"  # Mechanical is out, whatever the CGPA is.


def test_a_vague_cgpa_uses_the_office_answer(revision):
    make_cgpa_vague(revision)
    change(revision, "min_cgpa")["resolved_value"] = 7.5
    assert outcome(revision, "meera") == "newly_eligible"
    # The number is known now, but the office has not said if it applies to Rohan.
    assert outcome(revision, "rohan") == "office_must_decide"


def test_vague_branches_hold_a_student_who_meets_the_cgpa_rule(revision):
    change(revision, "branches").update(vague=True)
    assert outcome(revision, "kabir") == "office_must_decide"
    assert outcome(revision, "tara") == "not_affected"  # CGPA 7.1 is too low either way.


# Other notices


def test_a_removed_branch_waits_for_the_office_only_if_applied(revision):
    change(revision, "branches")["new"]["value"] = ["IT", "Electronics"]
    assert result(revision, "asha")["outcome"] == "office_must_decide"
    assert result(revision, "asha")["reason"] == "Already applied, but Computer is no longer included."
    assert outcome(revision, "dev") == "no_longer_eligible"


def test_the_reason_names_only_the_rule_that_applies(revision):
    change(revision, "branches")["new"]["value"] = ["Computer", "Electronics"]
    revision["questions"].append({"id": "q_branches", "change_id": "c_branches", "answer_type": "yes_no", "answer": "yes"})
    answer(revision, "q_min_cgpa", "no")
    assert result(revision, "rohan")["outcome"] == "no_longer_eligible"
    assert result(revision, "rohan")["reason"].startswith("IT is no longer included, and the office said")


def test_only_the_deadline_changed(revision):
    keep_only(revision, "deadline")
    assert outcome(revision, "asha") == "not_affected"  # Sent everything already.
    assert outcome(revision, "rohan") == "not_affected"
    assert outcome(revision, "meera") == "not_affected"  # Electronics is still not included.
    assert result(revision, "dev")["reason"] == "Can still apply, but the deadline is 4 days earlier."


@pytest.mark.parametrize("field", ["deadline", "documents"])
def test_the_office_confirms_what_was_there_before(revision, field):
    """The new notice left it out, and the office says that it stays the same. So nobody hears that it moved."""
    keep_only(revision, field)
    same = change(revision, field)
    same.update(new={"value": None, "quote": None, "page": None, "vague": True}, resolved_value=same["old"]["value"])
    revision["questions"] = []
    assert outcome(revision, "dev") == "not_affected"  # Can apply, but has not done it yet.
    assert outcome(revision, "asha") == "not_affected"


def test_corrected_details_count_more_than_an_earlier_removal(revision):
    keep_only(revision, "deadline")
    revision["unchanged"]["min_cgpa"] = 7.5
    revision["earlier"] = {"min_cgpa": {"rohan": "no_longer_eligible"}}
    assert outcome(revision, "rohan") == "no_longer_eligible"  # Still 7.2.
    assert outcome(revision, {**EVERYONE["rohan"], "cgpa": 9.0}) == "newly_eligible"


def test_only_the_branches_changed(revision):
    keep_only(revision, "branches")
    assert outcome(revision, "dev") == "not_affected"
    assert result(revision, "meera")["reason"] == "Electronics is now included, and CGPA 7.9 meets the minimum of 7.0."


def test_an_unchanged_rule_never_removes_an_applicant(revision):
    keep_only(revision, "deadline", "documents")
    revision["unchanged"]["min_cgpa"] = 7.5  # Rohan (7.2) was allowed to stay in an earlier version.
    assert outcome(revision, "rohan") == "new_task"


def test_a_missing_unchanged_value_stops_instead_of_guessing(revision):
    keep_only(revision, "deadline")
    del revision["unchanged"]
    with pytest.raises(ValueError, match="branches"):
        add_outcomes(revision, STUDENTS)


def test_cgpa_equal_to_the_minimum_is_enough(revision):
    assert outcome(revision, {**EVERYONE["meera"], "cgpa": 7.5}) == "newly_eligible"


# Every mix of student, rule and answer


def test_nobody_who_applied_is_removed_without_a_yes(revision):
    branches = ["Computer", "IT", "Electronics", "Mechanical"]
    for branch, cgpa, applied, submitted in product(
        branches, [6.9, 7.0, 7.2, 7.5, 9.0], [True, False], [[], ["resume"], ["resume", "semester 5 marksheet"]]
    ):
        student = {"id": "x", "name": "X", "branch": branch, "cgpa": cgpa, "applied": applied, "submitted": submitted}
        found = {}
        for reply in (None, "yes", "no"):
            answer(revision, "q_min_cgpa", reply)
            found[reply] = outcome(revision, student)
            if applied and reply != "yes":
                assert found[reply] != "no_longer_eligible", student
        if not applied:
            assert found[None] == found["yes"] == found["no"], student  # Always follows the new rule.
        if branch != "Mechanical":
            # A student waits exactly when the two answers would give different outcomes.
            assert (found[None] == "office_must_decide") == (found["yes"] != found["no"]), student
