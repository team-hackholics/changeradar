"""Rules that are not one of our fields, such as "No active backlogs". No AI is asked here."""

import json

import pytest
from test_home import call, client, setup, upload as upload_sample  # noqa: F401  (setup is used by every test)

import compare
import extra_rules
import reader
import store
import upload

BACKLOGS, OTHER = "x_active_backlogs", "x_other_"
LINE = "No active backlogs are allowed."


def read(*lines, **rule):
    """What the reader makes of these lines, when the AI says that the first one is a rule."""
    notice = reader.Notice(["\n".join(lines)])
    found = [{"fact": None, "value": None, "quote": lines[0], **rule}]
    return extra_rules.from_answer(found, notice, reader.find_page)


# Reading


@pytest.mark.parametrize(
    "line, fact, value",
    [
        (LINE, "active_backlogs", 0),
        ("Students with active backlogs cannot apply.", "active_backlogs", 0),
        ("Not more than 2 active backlogs", "active_backlogs", 2),
        ("Only final year students can apply.", "study_year", 4),
        ("Minimum 60% in class 12", "class_12", 60),
        ("At least 60 percent in SSC", "class_10", 60),
    ],
)
def test_a_simple_rule_is_understood(line, fact, value):
    rule = read(line, fact=fact, value=value)[f"x_{fact}"]
    assert rule["value"]["value"] == value and rule["page"] == 1
    assert rule["vague"]  # The office must always confirm it.


@pytest.mark.parametrize(
    "line, fact, value",
    [
        ("Not more than two active backlogs", "active_backlogs", 0),
        ("No active backlogs in semester 5", "active_backlogs", 0),
        ("No history of backlogs", "active_backlogs", 0),
        ("No active backlogs, except for Mechanical", "active_backlogs", 0),
        ("Not more than 2 active backlogs", "active_backlogs", 1),
        ("Third year and above", "study_year", 3),
        ("Third year and final year students", "study_year", 4),
        ("Not for final year students", "study_year", 4),
        ("60% in class 10 and 70% in class 12", "class_12", 70),
        ("60% in class 12 or diploma", "class_12", 60),
        ("60% in class 10", "class_12", 60),
        ("A valid passport", "active_backlogs", 0),
        ("A valid passport", "passport", 1),
        ("A valid passport", ["passport"], {}),
        (LINE, "active_backlogs", True),
    ],
)
def test_anything_else_goes_to_the_office(line, fact, value):
    (name, rule), = read(line, fact=fact, value=value).items()
    assert name.startswith(OTHER) and rule["value"]["fact"] is None


def test_a_line_that_the_ai_cut_short_is_shown_in_full():
    (name, rule), = read("No active backlogs", fact="active_backlogs", value=0).items()
    assert name == BACKLOGS
    notice = reader.Notice(["No active backlogs, except in semester 1."])
    (name, rule), = extra_rules.from_answer([{"fact": "active_backlogs", "value": 0, "quote": "No active backlogs"}], notice, reader.find_page).items()
    assert name.startswith(OTHER) and rule["quote"] == "No active backlogs, except in semester 1."


def test_a_line_that_is_not_in_the_notice_is_still_asked():
    notice = reader.Notice(["Something else"])
    (_, rule), = extra_rules.from_answer([{"fact": "active_backlogs", "value": 0, "quote": LINE}], notice, reader.find_page).items()
    assert rule["page"] is None and rule["value"]["fact"] is None


@pytest.mark.parametrize("found", [None, "x", [None], [{}], [{"quote": ""}], {"fact": "active_backlogs"}])
def test_a_broken_answer_is_ignored(found):
    assert extra_rules.from_answer(found, reader.Notice(["x"]), reader.find_page) == {}


# The whole way, with our sample notices


def answer(question, reply):
    return call("POST", f"revisions/rev1/questions/{question}", json={"answer": reply})


def outcomes(revision=None):
    return {item["student_id"]: item["outcome"] for item in (revision or store.load("rev1"))["outcomes"]}


@pytest.fixture
def other():
    """The name of the passport rule."""
    revision = upload_sample("internship")
    return next(change["field"] for change in revision["changes"] if change["field"].startswith(OTHER))


def test_the_office_is_asked_about_both_rules(other):
    revision = store.load("rev1")
    assert [change["field"] for change in revision["changes"]] == [BACKLOGS, other]
    backlogs, passport = revision["questions"]
    assert (backlogs["answer_type"], passport["answer_type"]) == ("yes_no", "text")
    assert "Should we check this rule for every student: no active backlogs?" in backlogs["text"]
    assert "“Applicants must have a valid passport”" in passport["text"] and "Which students do not meet it?" in passport["text"]
    assert all(question["fixed_text"] == question["text"] for question in revision["questions"])  # Not for the AI to reword.
    # Kabir's branch is not included, so nothing here can change that.
    assert outcomes() == {"asha": "office_must_decide", "rohan": "office_must_decide", "meera": "office_must_decide", "kabir": "not_affected"}


def test_answers_decide_who_can_apply(other):
    answer(f"q_{BACKLOGS}_value", "yes")
    answer(f"q_{other}_value", "meera")
    assert [q["id"] for q in store.load("rev1")["questions"]] == [f"q_{BACKLOGS}_value", f"q_{BACKLOGS}", f"q_{other}_value"]
    assert outcomes()["rohan"] == "office_must_decide"  # Applied, with a backlog.
    answer(f"q_{BACKLOGS}", "yes")
    revision = store.load("rev1")
    assert outcomes() == {"asha": "not_affected", "rohan": "no_longer_eligible", "meera": "no_longer_eligible", "kabir": "not_affected"}
    reasons = {item["student_id"]: item["reason"] for item in revision["outcomes"]}
    assert reasons["meera"] == "Could apply before, but the rule “Applicants must have a valid passport” is not met."
    call("POST", "revisions/rev1/approve", json={"change_ids": [change["id"] for change in revision["changes"]]})
    task, = [task for task in store.load("rev1")["tasks"] if task["student_id"] == "rohan"]
    assert task["status"] == "todo" and task["title"] == "You are no longer eligible" and task["quote"] == LINE
    assert task["detail"].startswith("The notice “Summer internship drive” says “No active backlogs are allowed”. By the college’s records, you do not meet this.")
    task, = [task for task in store.load("rev1")["tasks"] if task["student_id"] == "meera"]
    assert task["detail"].endswith("The office confirmed that you do not meet this.")


def test_applicants_can_stay(other):
    answer(f"q_{BACKLOGS}_value", "yes")
    answer(f"q_{BACKLOGS}", "no")
    answer(f"q_{other}_value", "none")
    assert set(outcomes().values()) == {"not_affected"}


def test_no_means_that_it_is_not_a_rule(other):
    answer(f"q_{BACKLOGS}_value", "no")
    answer(f"q_{other}_value", "none")
    assert set(outcomes().values()) == {"not_affected"}
    assert len(store.load("rev1")["questions"]) == 2


def test_a_new_answer_replaces_the_old_one(other):
    answer(f"q_{other}_value", "Meera, asha")
    assert outcomes()["meera"] == "no_longer_eligible"
    answer(f"q_{other}_value", "None")
    assert outcomes()["meera"] == "not_affected"


@pytest.mark.parametrize("reply", ["Mira", "", ",", "Meera, Mira"])
def test_a_name_we_do_not_know(other, reply):
    result = client.post(f"/api/revisions/rev1/questions/q_{other}_value", json={"answer": reply})
    assert result.status_code in (400, 422)
    assert store.load("rev1")["changes"][1]["resolved_value"] is None


def test_no_student_sees_who_was_named(other):
    answer(f"q_{BACKLOGS}_value", "yes")
    answer(f"q_{BACKLOGS}", "yes")
    answer(f"q_{other}_value", "Meera")
    call("POST", "revisions/rev1/approve", json={"change_ids": [change["id"] for change in store.load("rev1")["changes"]]})
    pages = [call("GET", f"students/{student}/{page}") for student in ("asha", "rohan") for page in ("home", "tasks")]
    pages.append(call("POST", "students/asha/ask", json={"question": "What changed?"}))
    assert pages[-1]["blocks"]
    for page in pages:
        assert "meera" not in json.dumps(page).lower() and "not_met" not in json.dumps(page)


# Versions


def field(value, quote=LINE, **more):
    text = extra_rules._text("active_backlogs", value)
    return {"value": {"fact": "active_backlogs", "value": value, "text": text, **more}, "page": 1, "quote": quote, "vague": not more}


def test_a_confirmed_rule_is_not_asked_again():
    old = {BACKLOGS: field(0, confirmed=True)}
    new = extra_rules.keep_confirmed(old, {BACKLOGS: field(0)})
    assert compare.find_changes(old, new) == []
    assert compare.find_unchanged(old, new)[BACKLOGS]["confirmed"]


def test_a_different_or_missing_rule_is_asked_again():
    old = {BACKLOGS: field(0, confirmed=True)}
    assert compare.find_changes(old, extra_rules.keep_confirmed(old, {BACKLOGS: field(2)}))
    change, = compare.find_changes(old, {})
    _, text = extra_rules.question({"changes": [change]}, change, store.load_students())
    assert text.endswith("The new one does not mention it. Does this rule still count?")


def test_a_line_that_was_not_a_rule_can_go():
    assert compare.find_changes({BACKLOGS: field(0, confirmed=True, off=True)}, {}) == []


def decide(old, new, reply):
    """The outcomes after the office answered the first question."""
    revision = {
        "id": "rev1", "status": "published", "previous_revision_id": None, "notice_type": "placement", "title": "Drive", "fields": new,
        "changes": compare.find_changes(old, new),
        "unchanged": {**compare.find_unchanged(old, new), "branches": ["IT", "Computer"]}, "questions": [], "tasks": [], "outcomes": [],
    }
    revision = upload.run_office_steps(revision)
    change = revision["changes"][0]
    change["resolved_value"], revision["questions"][0]["answer"] = extra_rules.read_answer(revision, change, store.load_students(), reply)
    return upload.run_office_steps(revision)


@pytest.fixture
def isha(monkeypatch):
    """Isha did not apply, and has one backlog."""
    student = {**store.load_students()[1], "id": "isha", "name": "Isha", "applied": False}
    monkeypatch.setattr(store, "load_students", lambda: [student])


def test_a_rule_that_is_gone_lets_students_in(isha):
    revision = decide({BACKLOGS: field(0)}, {}, "no")
    assert outcomes(revision) == {"isha": "newly_eligible"}
    assert "does not stop this student any more" in revision["outcomes"][0]["reason"]


def test_a_rule_that_still_counts_changes_nothing(isha):
    assert outcomes(decide({BACKLOGS: field(0)}, {}, "yes")) == {"isha": "not_affected"}


@pytest.mark.parametrize("reply", ["yes", "no"])
def test_the_same_rule_in_both_notices_changes_nothing(isha, reply):
    assert outcomes(decide({BACKLOGS: field(0)}, {BACKLOGS: field(0)}, reply)) == {"isha": "not_affected"}


def test_a_softer_rule_lets_students_in(isha):
    assert outcomes(decide({BACKLOGS: field(0)}, {BACKLOGS: field(1)}, "yes")) == {"isha": "newly_eligible"}


def test_a_student_without_this_detail_is_never_guessed(isha, monkeypatch):
    student = {key: value for key, value in store.load_students()[0].items() if key != "active_backlogs"}
    revision = decide({}, {BACKLOGS: field(0)}, "yes")
    monkeypatch.setattr(store, "load_students", lambda: [student])
    revision["changes"][0]["resolved_value"].pop("not_met", None)
    revision = upload.run_office_steps(revision)
    assert outcomes(revision) == {"isha": "office_must_decide"}


# A longer list of students


def named(reply, students, value=None):
    """Who does not meet the rule, after this answer."""
    rule = field(0) if value is None else {**field(0), "value": value}
    change = compare.find_changes({}, {BACKLOGS: rule})[0]
    revision = {"changes": [change]}
    assert extra_rules.question(revision, change, students)[0] == "text"
    return extra_rules.read_answer(revision, change, students, reply)[0]["not_met"]


PASSPORT = {"fact": None, "value": None, "text": "The office checks this"}
TWINS = [{"id": "rahul-1", "name": "Rahul"}, {"id": "rahul-2", "name": "Rahul"}, {"id": "tara", "name": "Tara"}]


def test_two_students_with_the_same_name_are_never_mixed_up():
    with pytest.raises(ValueError, match="Please write the id: rahul-1, rahul-2"):
        named("Rahul", TWINS, PASSPORT)
    assert named("rahul-2, Tara", TWINS, PASSPORT) == ["rahul-2", "tara"]


def test_the_records_we_have_still_count():
    students = [*store.load_students(), {"id": "tara", "name": "Tara"}]
    assert named("none", students) == ["rohan"]
    assert named("Tara", students) == ["rohan", "tara"]


def test_a_long_list_is_not_repeated_in_full():
    students = [{"id": f"s{number}", "name": f"Student {number}"} for number in range(200)]
    with pytest.raises(ValueError, match="Student 9 and 190 more"):
        named("Mira", students, PASSPORT)
