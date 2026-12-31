"""Writes the questions for the office, and checks and saves the answers.

The questions are written by fixed rules. wording.py may then ask the AI for plainer words. We ask in two cases:
1. A line in the new notice is vague, so we need the real value.
2. A new rule could remove a student who has already applied, so the office must decide.
"""

import re
from datetime import datetime, timedelta, timezone

import extra_rules
import store
import wording
from reader import BRANCHES
from rules import (
    NOTICE_TYPES,  # noqa: F401  (upload.py reads it: we can ask about the same types that rules.py knows)
    eligibility,
    is_unclear,
    join_words,
    new_value,
    notice_type,
    passes,
    remember_earlier,
    rule_name,
    show_rupees,
    was_removed,
    was_unclear,
)

INDIA = timezone(timedelta(hours=5, minutes=30))

# For each field: what we call it, the type of answer we need, and what we ask.
FIELDS = {
    "deadline": ("deadline", "datetime", "What is the new deadline?"),
    "documents": ("documents", "text", "Which documents must students submit?"),
    "branches": ("branches", "text", "Which branches can apply?"),
    "min_cgpa": ("minimum CGPA", "number", "What is the new minimum CGPA?"),
    "reporting_time": ("reporting time", "time", "What time should students report?"),
    "max_income": ("family income limit", "number", "What is the new limit, in rupees a year?"),
    "subject": ("subject", "text", "Which subject is the exam about?"),
    "exam_time": ("exam time", "datetime", "When does the exam start?"),
    "hall": ("hall", "text", "Where is the exam?"),
    "fee": ("exam fee", "number", "What is the exam fee, in rupees?"),
}


# Answers worth showing again. Not yes or no, which decides who can apply, and not dates:
# "by Friday" is another day each time.
REMEMBERED = ("time", "number", "text")


class BadAnswer(Exception):
    """The office can fix this by typing a different answer."""


class NotAllowed(Exception):
    """This cannot be done at this point, for example approving before answering."""


def add_questions(revision: dict, students: list[dict]) -> dict:
    """Fill in revision["questions"] and each change's status, and return the revision.

    This runs again after every answer, so answers we already have are kept.
    """
    students = remember_earlier(revision, students)
    before = {question["id"]: question for question in revision.get("questions", [])}
    answers = {question_id: question["answer"] for question_id, question in before.items()}
    revision["questions"] = []
    for change in revision["changes"]:
        questions = _questions_for(revision, change, students)
        for question in questions:
            question["answer"] = answers.get(question["id"])
            _keep_wording(question, before.get(question["id"]))
        revision["questions"] += questions
        # An approved change stays approved. Only a new question opens it again: someone may
        # apply after the approval, and then the office must say if the new rule removes them.
        is_new = any(question["id"] not in answers for question in questions)
        if change["status"] != "approved" or is_new:
            waiting = any(question["answer"] is None for question in questions)
            change["status"] = "needs_answer" if waiting else "clear"
    _show_earlier_answers(revision)
    wording.later(revision)
    return revision


def _keep_wording(question: dict, before: dict | None) -> None:
    """The AI's words stay, as long as the fixed question under them is still the same."""
    if before and before.get("fixed_text") == question["text"]:
        question["fixed_text"], question["text"] = question["text"], before["text"]


def _show_earlier_answers(revision: dict) -> None:
    """For the same unclear line, add what the office answered last time. The office still has to choose it."""
    if revision.get("owner"):
        return  # A student uploaded this one, and the student answers its questions.
    asked = [q for q in revision["questions"] if q["answer"] is None and q["answer_type"] in REMEMBERED]
    if not asked:
        return
    earlier = _office_answers(revision["id"])
    changes = {change["id"]: change for change in revision["changes"]}
    for question in asked:
        if found := earlier.get(_same_line(revision, changes[question["change_id"]])):
            question["earlier"] = found


def _office_answers(revision_id: str) -> dict:
    """Every answer the office gave and then approved, by the unclear line. A newer answer wins."""
    found = {}
    others = [item for item in store.load_all() if item["id"] != revision_id and not item.get("owner")]
    for other in sorted(others, key=lambda item: int(item["id"].removeprefix("rev"))):
        approved = {change["id"]: change for change in other["changes"] if change["status"] == "approved"}
        for question in other["questions"]:
            change = approved.get(question["change_id"])
            if change and question["answer"] is not None and question["answer_type"] in REMEMBERED:
                if line := _same_line(other, change):
                    found[line] = {"answer": question["answer"], "from": other["title"]}
    return found


def _same_line(revision: dict, change: dict) -> tuple[str, str, str] | None:
    """Two questions are about the same thing when the notice type, the field and the words all match.

    Only the fields in FIELDS. Another rule's answer can be a list of students, and that list may be different now.
    """
    words = " ".join((change["new"]["quote"] or "").lower().split()).strip(" .,;:!")
    return (notice_type(revision), change["field"], words) if words and change["field"] in FIELDS else None


def _questions_for(revision: dict, change: dict, students: list[dict]) -> list[dict]:
    field = change["field"]
    if field == "subject":
        return _subject_questions(revision, change)
    questions = []
    is_rule = field in eligibility(revision)

    if was_unclear(change):
        # A rule can need two questions, so this one gets a longer id.
        question_id = f"q_{field}_value" if is_rule else f"q_{field}"
        if extra_rules.is_extra(field):
            answer_type, text = extra_rules.question(revision, change, students)
        else:
            answer_type, text = FIELDS[field][1], _value_text(revision, change)
        questions.append(_question(question_id, change, answer_type, text))
        if extra_rules.is_extra(field):
            # Marked as already worded, so the AI never rewrites it. "Who does not meet it?" must not become "Who meets it?".
            questions[-1]["fixed_text"] = text

    # We can only ask this once the new rule is known.
    if is_rule and not is_unclear(change):
        value = new_value(revision, field)
        # Someone an earlier version removed is still out, so there is nothing to ask about them.
        # Nobody applies for an exam, so this is never asked there.
        if any(
            student["applied"] and not passes(student, field, value) and not was_removed(revision, student, field)
            for student in students
        ):
            text = f"Does the new {rule_name(revision, field)} apply to students who have already applied?"
            questions.append(_question(f"q_{field}", change, "yes_no", text))
    return questions


def _subject_questions(revision: dict, change: dict) -> list[dict]:
    """Another subject can mean another exam. Then nothing in the two notices may be compared."""
    questions = []
    if change["new"]["value"] is None:
        questions.append(_question("q_subject_value", change, "text", _value_text(revision, change)))
    old, new = change["old"]["value"], new_value(revision, "subject")
    if new and new.lower() != (old or "").lower():
        before = f"is about {old}" if old else "does not give a clear subject"
        text = f"The first notice {before}, and the new one is about {new}. Are both notices about the same exam?"
        questions.append(_question("q_subject", change, "yes_no", text))
    return questions


def _question(question_id: str, change: dict, answer_type: str, text: str) -> dict:
    return {"id": question_id, "change_id": change["id"], "answer_type": answer_type, "answer": None, "text": text}


def _value_text(revision: dict, change: dict) -> str:
    name, _, ask = FIELDS[change["field"]]
    if change["field"] == "branches" and notice_type(revision) == "exam":
        ask = "Which branches have this exam?"  # Nobody applies for an exam.
    if change["field"] == "deadline" and notice_type(revision) == "exam":
        ask = "What is the last date and time for the exam form?"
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
    if field in ("deadline", "exam_time"):
        moment = datetime.fromisoformat(value)
        return f"{moment.day} {moment:%B}, {_show_time(moment)}"
    if field == "min_cgpa":
        return str(float(value))
    if field == "max_income":
        return f"{show_rupees(value)} a year"
    if field == "fee":
        return show_rupees(value)
    return value if isinstance(value, str) else join_words(value)


def _show_time(moment: datetime) -> str:
    return f"{moment.hour % 12 or 12}:{moment.minute:02d} {'AM' if moment.hour < 12 else 'PM'}"


# Saving an answer


def save_answer(revision: dict, question: dict, answer) -> None:
    """Check one answer and save it. Afterwards, run the office steps again."""
    change = next(change for change in revision["changes"] if change["id"] == question["change_id"])
    if change["status"] == "approved":
        raise NotAllowed("This change is already approved, so its answer cannot be changed.")

    is_extra = extra_rules.is_extra(change["field"]) and question["id"].endswith("_value")
    if question["answer_type"] == "yes_no" and not is_extra:
        reply = str(answer).strip().lower()
        if reply not in ("yes", "no"):
            raise BadAnswer("Please answer yes or no.")
        question["answer"] = reply
        return

    shown = None
    if is_extra:
        students = [item for item in store.load_students() if revision.get("owner") in (None, item["id"])]
        try:
            value, shown = extra_rules.read_answer(revision, change, students, answer)
        except ValueError as error:
            raise BadAnswer(str(error)) from None
    elif change["field"] == "subject":
        value = _read_subject(change, answer)
    else:
        value = _read_value(change["field"], question["answer_type"], answer)
    if value != change["resolved_value"]:
        # A different value is a different rule, so an earlier yes or no does not count any more.
        for other in revision["questions"]:
            if other["change_id"] == change["id"] and other["answer_type"] == "yes_no":
                other["answer"] = None
    change["resolved_value"] = value
    question["answer"] = shown or ((", ".join(value) or "none") if isinstance(value, list) else value)


def _read_subject(change: dict, answer) -> str:
    """A spelling mistake here would mean that nobody hears about the exam, so accept only subjects we know."""
    known = {subject.lower(): subject for student in store.load_students() for subject in student["subjects"]}
    if old := change["old"]["value"]:
        known[old.lower()] = old
    text = " ".join(str(answer).split())
    if text.lower() not in known:
        raise BadAnswer(f"We do not know the subject “{text}”. Please use: {', '.join(sorted(known.values()))}.")
    return known[text.lower()]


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

    if field == "hall":
        if not text:
            raise BadAnswer("Please write where the exam is, for example Hall B.")
        return " ".join(text.split())

    if field == "max_income":
        try:
            number = float(text.replace(",", ""))
        except ValueError:
            number = 0
        # "2.5" would mean lakh, and 25000 could be for a month, so ask for the full amount.
        if not 1000 <= number < 1e9:
            raise BadAnswer("Please give the limit in rupees a year, for example 250000.")
        return round(number)

    if field == "fee":
        amount = text.replace(",", "")
        if not re.fullmatch(r"\d{1,6}(\.0+)?", amount) or float(amount) == 0:
            raise BadAnswer("Please give the exam fee in whole rupees, for example 1200.")
        return round(float(amount))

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
    if field == "documents" and items == ["none"]:
        return []  # No documents are needed, so nobody has to upload "none".
    if field != "branches":
        return items
    # A spelling mistake here would remove a whole branch, so accept only branches we know.
    unknown = [item for item in items if item not in BRANCHES]
    if unknown:
        raise BadAnswer(f"We do not know the branch “{unknown[0]}”. Please use: {', '.join(BRANCHES.values())}.")
    return [BRANCHES[item] for item in items]
