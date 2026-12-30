"""The office's last answer for the same unclear line is shown, and never used by itself."""

import pytest

import questions
import store
from questions import add_questions, save_answer


def notice(revision_id, field="reporting_time", quote="Report in the morning", owner=None, status="needs_answer"):
    change = {
        "id": f"c_{field}",
        "field": field,
        "status": status,
        "resolved_value": None,
        "vague": True,
        "old": {"value": None, "quote": "", "page": None},
        "new": {"value": None, "quote": quote, "page": 1},
    }
    revision = {"id": revision_id, "title": "Placement drive", "changes": [change], "questions": []}
    if owner:
        revision["owner"] = owner
    return revision


def answered(revision_id, answer="10:00", approve=True, **options):
    revision = add_questions(notice(revision_id, **options), [])
    revision["questions"][0]["answer"] = answer
    revision["changes"][0]["status"] = "approved" if approve else "clear"
    store.save(revision)


def asked(**options):
    return add_questions(notice("rev9", **options), [])["questions"][0]


def test_the_same_line_shows_the_last_answer_but_does_not_answer():
    answered("rev1", "09:45")
    answered("rev2", "10:00")
    question = asked(quote="  report in the Morning. ")
    assert question["earlier"] == {"answer": "10:00", "from": "Placement drive"}
    assert question["answer"] is None
    revision = add_questions(notice("rev9"), [])
    save_answer(revision, revision["questions"][0], revision["questions"][0]["earlier"]["answer"])
    assert revision["changes"][0]["resolved_value"] == "10:00"


@pytest.mark.parametrize(
    "before, now",
    [
        ({"quote": "Report early"}, {}),  # Other words.
        ({"field": "hall"}, {}),  # Another field.
        ({"approve": False}, {}),  # The office never approved it.
        ({"owner": "asha"}, {}),  # A student answered that one.
        ({}, {"owner": "asha"}),  # A student answers this one.
        ({}, {"quote": ""}),  # There is no line to match.
    ],
)
def test_nothing_is_suggested_when_it_may_not_be_the_same(before, now):
    answered("rev1", **before)
    assert "earlier" not in asked(**now)


def test_a_date_is_never_suggested():
    answered("rev1", "2027-01-10T17:00:00+05:30", field="deadline", quote="by Friday")
    assert "earlier" not in asked(field="deadline", quote="by Friday")


def test_an_answer_about_another_rule_is_not_remembered():
    """Such an answer can list students, and the students may be different now."""
    revision = notice("rev1", field="x_gap", quote="No gap years allowed", status="approved")
    revision["questions"] = [{"id": "q_x_gap_value", "change_id": "c_x_gap", "answer_type": "text", "answer": "Rohan"}]
    store.save(revision)
    new = notice("rev9", field="x_gap", quote="No gap years allowed")
    new["questions"] = [{"id": "q_x_gap_value", "change_id": "c_x_gap", "answer_type": "text", "answer": None}]
    assert questions._office_answers("rev9") == {}
    questions._show_earlier_answers(new)
    assert "earlier" not in new["questions"][0]
