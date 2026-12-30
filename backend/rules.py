"""Decides the outcome for each student, with the reason ("Why me?").

This is ordinary code. No AI is used here, and no student record leaves this file.
The rules are the Outcome table in DATA_FORMAT.md.
"""

from datetime import datetime
from itertools import product

# The two fields that decide who may apply.
ELIGIBILITY = ("branches", "min_cgpa")


def add_outcomes(revision: dict, students: list[dict]) -> dict:
    """Fill in revision["outcomes"], one for each student, and return the revision."""
    revision["outcomes"] = [_decide(revision, student) for student in students]
    return revision


def _decide(revision: dict, student: dict) -> dict:
    could_apply = all(_passes(student, field, _old_value(revision, field)) for field in ELIGIBILITY)
    news = _news(revision, student)

    # While a question is open, a rule can go either way. Work out the outcome for every
    # possible answer. If they are not all the same, this student has to wait for the office.
    answers = [_possible_results(revision, student, field) for field in ELIGIBILITY]
    outcomes = {_outcome(student, could_apply, all(passed), news) for passed in product(*answers)}
    outcome = outcomes.pop() if len(outcomes) == 1 else "office_must_decide"

    return {
        "student_id": student["id"],
        "outcome": outcome,
        "reason": _reason(revision, student, outcome, news),
    }


def _outcome(student: dict, could_apply: bool, can_apply: bool, news: list[str]) -> str:
    """The Outcome table, for a student whose result is certain."""
    if student["applied"]:
        if not can_apply:
            return "no_longer_eligible"
        return "new_task" if news else "not_affected"
    if can_apply and could_apply:
        return "new_task" if news else "not_affected"
    if can_apply:
        return "newly_eligible"
    return "no_longer_eligible" if could_apply else "not_affected"


def _possible_results(revision: dict, student: dict, field: str) -> set[bool]:
    """Can this student pass this rule? {True}, {False}, or both if the office must answer first."""
    change = _change(revision, field)
    if change is None:
        # The rule is the same as before, so it cannot remove someone who has already applied.
        return {True} if student["applied"] else {_passes(student, field, _new_value(revision, field))}
    if _is_unclear(change):
        return {True, False}
    if _passes(student, field, _new_value(revision, field)):
        return {True}
    if not student["applied"]:
        return {False}
    # Already applied, but does not meet the new rule. Only the office can decide this.
    return {"yes": {False}, "no": {True}}.get(_yes_no_answer(revision, field), {True, False})


def _passes(student: dict, field: str, value) -> bool:
    if value is None:  # The notice sets no limit.
        return True
    return student["branch"] in value if field == "branches" else student["cgpa"] >= value


# Reading the revision


def _change(revision: dict, field: str) -> dict | None:
    return next((change for change in revision["changes"] if change["field"] == field), None)


def _is_unclear(change: dict) -> bool:
    """True until the office answers. A value whose quote was not found is not trusted either."""
    return change["resolved_value"] is None and (change["vague"] or change["new"]["value"] is None)


def _old_value(revision: dict, field: str):
    change = _change(revision, field)
    return change["old"]["value"] if change else _unchanged_value(revision, field)


def _new_value(revision: dict, field: str):
    """The office's answer if there is one, and what the notice said if not."""
    change = _change(revision, field)
    if change is None:
        return _unchanged_value(revision, field)
    return change["new"]["value"] if change["resolved_value"] is None else change["resolved_value"]


def _unchanged_value(revision: dict, field: str):
    """A field that is the same in both notices is not in `changes`, but we still need its value."""
    try:
        return revision["unchanged"][field]
    except KeyError:
        # Stop here. Guessing could give a student the wrong outcome.
        raise ValueError(f"{field} is not in the changes, and its value is missing from 'unchanged'.") from None


def _yes_no_answer(revision: dict, field: str) -> str | None:
    """Does the new rule also apply to students who have already applied?"""
    change = _change(revision, field)
    for question in revision.get("questions", []):
        if question["change_id"] == change["id"] and question["answer_type"] == "yes_no":
            return question["answer"]
    return None


# Writing the reasons


def _news(revision: dict, student: dict) -> list[str]:
    """What is new for this student to do or know, apart from who may apply."""
    deadline = _change(revision, "deadline")
    documents = _change(revision, "documents")
    reporting = _change(revision, "reporting_time")
    news = []

    if documents and _is_unclear(documents):
        news.append("the new list of documents is not clear yet")
    elif student["applied"] and (documents or deadline):
        missing = [item for item in _new_value(revision, "documents") if item not in student["submitted"]]
        if missing:
            news.append(f"the {_join(missing)} {'is' if len(missing) == 1 else 'are'} missing")
    elif documents:
        added = [item for item in _new_value(revision, "documents") if item not in (documents["old"]["value"] or [])]
        verb = "is" if len(added) == 1 else "are"
        news.append(f"the {_join(added)} {verb} now needed" if added else "fewer documents are needed")

    # The deadline does not matter to a student who has already sent everything.
    if deadline and (news or not student["applied"]):
        news.append(_deadline_news(deadline))

    if reporting and not news:
        news.append(f"the reporting time {'is not clear yet' if _is_unclear(reporting) else 'has changed'}")
    return news


def _deadline_news(change: dict) -> str:
    if _is_unclear(change):
        return "the new deadline is not clear yet"
    if change["old"]["value"] is None:
        return "there is now a deadline"
    old = datetime.fromisoformat(change["old"]["value"])
    new = datetime.fromisoformat(change["resolved_value"] or change["new"]["value"])
    days = abs((new.date() - old.date()).days)
    direction = "earlier" if new < old else "later"
    if days == 0:
        return f"the deadline is {direction} on the same day"
    return f"the deadline is {days} {'day' if days == 1 else 'days'} {direction}"


def _problem(revision: dict, student: dict, field: str) -> str | None:
    """Why this student does not meet the new rule, or None if they do or it is still unclear."""
    change = _change(revision, field)
    value = _new_value(revision, field)
    if (change and _is_unclear(change)) or _passes(student, field, value):
        return None
    if field == "min_cgpa":
        return f"CGPA {float(student['cgpa'])} is below the {'new ' if change else ''}minimum of {float(value)}"
    if _passes(student, field, _old_value(revision, field)):
        return f"{student['branch']} is no longer included"
    return f"{student['branch']} is not included in either version"


def _reason(revision: dict, student: dict, outcome: str, news: list[str]) -> str:
    # Only the rules that really stop this student, so not one the office said does not apply.
    stopped_by = [field for field in ELIGIBILITY if _possible_results(revision, student, field) == {False}]
    problems = [_problem(revision, student, field) for field in stopped_by]

    if outcome == "office_must_decide":
        return _waiting_reason(revision, student)

    if outcome == "no_longer_eligible":
        if student["applied"]:
            return f"{_join(problems)}, and the office said this also applies to students who have already applied."
        return f"Could apply before, but {_join(problems)}."

    if outcome == "newly_eligible":
        parts = []
        if not _passes(student, "branches", _old_value(revision, "branches")):
            parts.append(f"{student['branch']} is now included")
        minimum = _new_value(revision, "min_cgpa")
        if minimum is not None:
            new = "new " if _change(revision, "min_cgpa") else ""
            parts.append(f"CGPA {float(student['cgpa'])} meets the {new}minimum of {float(minimum)}")
        return ", and ".join(parts) + "."

    if outcome == "new_task":
        reason = f"{'Already applied' if student['applied'] else 'Can still apply'}, but {_join(news)}."
        if student["applied"] and any(_change(revision, field) and _problem(revision, student, field) for field in ELIGIBILITY):
            reason += " The office said the new rule does not apply to students who have already applied."
        return reason

    # not_affected
    if student["applied"]:
        return "Already applied, and nothing changes for this student."
    if problems:
        return f"{_join(problems)}."
    return "Can still apply, and nothing changes for this student."


def _waiting_reason(revision: dict, student: dict) -> str:
    sentences = []
    for field in ELIGIBILITY:
        if len(_possible_results(revision, student, field)) == 1:
            continue
        if _is_unclear(_change(revision, field)):
            name = "minimum CGPA" if field == "min_cgpa" else "list of branches"
            sentences.append(f"The new {name} is not clear yet.")
        elif field == "min_cgpa":
            minimum = float(_new_value(revision, field))
            sentences.append(
                f"Already applied with CGPA {float(student['cgpa'])}, which is below the new minimum of {minimum}."
            )
        else:
            sentences.append(f"Already applied, but {_problem(revision, student, field)}.")
    return " ".join(sentences)


def _join(parts: list[str]) -> str:
    """["a", "b", "c"] becomes "a, b and c"."""
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"
