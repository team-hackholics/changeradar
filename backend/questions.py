"""Writes the questions for the office, and checks and saves the answers.

No AI is used here. We ask in two cases:
1. A line in the new notice is vague, so we need the real value.
2. A new rule could remove a student who has already applied, so the office must decide.
"""

import re
from datetime import datetime, timedelta, timezone

from reader import BRANCHES
from rules import ELIGIBILITY, is_unclear, join_words, new_value, passes, remember_earlier, was_removed, was_unclear

INDIA = timezone(timedelta(hours=5, minutes=30))

# For each field: what we call it, the type of answer we need, and what we ask.
FIELDS = {
    "deadline": ("deadline", "datetime", "What is the new deadline?"),
    "documents": ("documents", "text", "Which documents must students submit?"),
    "branches": ("branches", "text", "Which branches can apply?"),
    "min_cgpa": ("minimum CGPA", "number", "What is the new minimum CGPA?"),
    "reporting_time": ("reporting time", "time", "What time should students report?"),
}


class BadAnswer(Exception):
    """The office can fix this by typing a different answer."""


class NotAllowed(Exception):
    """This cannot be done at this point, for example approving before answering."""


def add_questions(revision: dict, students: list[dict]) -> dict:
    """Fill in revision["questions"] and each change's status, and return the revision.

    This runs again after every answer, so answers we already have are kept.
    """
    students = remember_earlier(revision, students)
    answers = {question["id"]: question["answer"] for question in revision.get("questions", [])}
    revision["questions"] = []
    for change in revision["changes"]:
        questions = _questions_for(revision, change, students)
        for question in questions:
            question["answer"] = answers.get(question["id"])
        revision["questions"] += questions
        # An approved change stays approved. Only a new question opens it again: someone may
        # apply after the approval, and then the office must say if the new rule removes them.
        is_new = any(question["id"] not in answers for question in questions)
        if change["status"] != "approved" or is_new:
            waiting = any(question["answer"] is None for question in questions)
            change["status"] = "needs_answer" if waiting else "clear"
    return revision


def _questions_for(revision: dict, change: dict, students: list[dict]) -> list[dict]:
    field = change["field"]
    questions = []

    if was_unclear(change):
        # The CGPA and branches can need two questions, so this one gets a longer id.
        question_id = f"q_{field}_value" if field in ELIGIBILITY else f"q_{field}"
        questions.append(_question(question_id, change, FIELDS[field][1], _value_text(change)))

    # We can only ask this once the new rule is known.
    if field in ELIGIBILITY and not is_unclear(change):
        value = new_value(revision, field)
        # Someone an earlier version removed is still out, so there is nothing to ask about them.
        if any(
            student["applied"] and not passes(student, field, value) and not was_removed(revision, student, field)
            for student in students
        ):
            rule = "CGPA rule" if field == "min_cgpa" else "list of branches"
            text = f"Does the new {rule} apply to students who have already applied?"
            questions.append(_question(f"q_{field}", change, "yes_no", text))
    return questions


def _question(question_id: str, change: dict, answer_type: str, text: str) -> dict:
    return {"id": question_id, "change_id": change["id"], "answer_type": answer_type, "answer": None, "text": text}


def _value_text(change: dict) -> str:
    name, _, ask = FIELDS[change["field"]]
    old, new = change["old"], change["new"]

    if old["value"]:
        before = f"The first notice said {show_value(change['field'], old['value'])}."
    elif old["quote"]:
        before = f"The first notice said “{old['quote']}”."
    else:
        before = f"The first notice did not mention the {name}."

    if new["quote"] and new["page"] is not None:
        # "Report in the morning" reads better as "in the morning".
        words = re.sub(r"^(reporting time|report)\b[:\s]*", "", new["quote"], flags=re.IGNORECASE)
        now = f"The new one says “{(words or new['quote']).rstrip('.')}”."
    elif new["quote"]:
        now = f"We could not find a clear line about the {name} in the new one."
    else:
        now = f"The new one does not mention the {name}."
    return f"{before} {now} {ask}"


def show_value(field: str, value) -> str:
    """A value the way people write it, for example "9:30 AM" or "14 January, 5:00 PM"."""
    if field == "reporting_time":
        return _show_time(datetime.strptime(value, "%H:%M"))
    if field == "deadline":
        moment = datetime.fromisoformat(value)
        return f"{moment.day} {moment:%B}, {_show_time(moment)}"
    if field == "min_cgpa":
        return str(float(value))
    return join_words(value)


def _show_time(moment: datetime) -> str:
    return f"{moment.hour % 12 or 12}:{moment.minute:02d} {'AM' if moment.hour < 12 else 'PM'}"


# Saving an answer


def save_answer(revision: dict, question: dict, answer) -> None:
    """Check one answer and save it. Afterwards, run the office steps again."""
    change = next(change for change in revision["changes"] if change["id"] == question["change_id"])
    if change["status"] == "approved":
        raise NotAllowed("This change is already approved, so its answer cannot be changed.")

    if question["answer_type"] == "yes_no":
        reply = str(answer).strip().lower()
        if reply not in ("yes", "no"):
            raise BadAnswer("Please answer yes or no.")
        question["answer"] = reply
        return

    value = _read_value(change["field"], question["answer_type"], answer)
    if value != change["resolved_value"]:
        # A different value is a different rule, so an earlier yes or no does not count any more.
        for other in revision["questions"]:
            if other["change_id"] == change["id"] and other["answer_type"] == "yes_no":
                other["answer"] = None
    change["resolved_value"] = value
    question["answer"] = ", ".join(value) if isinstance(value, list) else value


def _read_value(field: str, answer_type: str, answer):
    """Turn what the office typed into the same type as the field's value."""
    text = str(answer).strip()

    if answer_type == "time":
        try:
            return datetime.strptime(text, "%H:%M").strftime("%H:%M")
        except ValueError:
            raise BadAnswer("Please give a time, for example 10:00.") from None

    if answer_type == "datetime":
        try:
            moment = datetime.fromisoformat(text)
        except ValueError:
            moment = None
        # Without a time we would have to guess one.
        if moment is None or ":" not in text:
            raise BadAnswer("Please give a date and a time, for example 2027-01-10T17:00.")
        moment = moment.replace(tzinfo=INDIA) if moment.tzinfo is None else moment.astimezone(INDIA)
        return moment.isoformat(timespec="seconds")

    if answer_type == "number":
        try:
            number = float(text)
        except ValueError:
            number = -1
        if not 0 <= number <= 10:
            raise BadAnswer("Please give a CGPA from 0 to 10, for example 7.5.")
        return number

    items = list(dict.fromkeys(" ".join(item.split()).lower() for item in text.split(",") if item.strip()))
    if not items:
        raise BadAnswer("Please write at least one item. Use commas between items.")
    if field != "branches":
        return items
    # A spelling mistake here would remove a whole branch, so accept only branches we know.
    unknown = [item for item in items if item not in BRANCHES]
    if unknown:
        raise BadAnswer(f"We do not know the branch “{unknown[0]}”. Please use: {', '.join(BRANCHES.values())}.")
    return [BRANCHES[item] for item in items]
