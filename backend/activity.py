"""The activity log of one notice: who did what, and when.

It is saved inside the revision, so it is never lost when the server restarts.
Times are always real, even when DEMO_NOW is set. Call `add` before you save the revision.
"""

from datetime import datetime

import extra_rules
import store
from progress import INDIA
from questions import show_value

APP = "ChangeRadar"
SHOWN = {"deadline", "documents", "branches", "min_cgpa", "reporting_time", "fee"}  # What show_value can write.
FIELDS = {
    "deadline": "deadline",
    "documents": "documents",
    "branches": "branches",
    "min_cgpa": "minimum CGPA",
    "reporting_time": "reporting time",
    "max_income": "family income limit",
    "subject": "subject",
    "exam_time": "exam time",
    "hall": "hall",
    "fee": "exam fee",
}


def field_name(field: str) -> str:
    return extra_rules.label(field) if extra_rules.is_extra(field) else FIELDS.get(field, field)


def add(revision: dict, who: str, what: str) -> None:
    now = datetime.now(INDIA).isoformat(timespec="seconds")
    revision.setdefault("log", []).append({"at": now, "who": who, "what": what})


def office(revision: dict) -> str:
    """A student who uploads a notice acts in place of the office."""
    return student(revision["owner"]) if revision.get("owner") else "Office"


def student(student_id: str) -> str:
    return next((item["name"] for item in store.load_students() if item["id"] == student_id), student_id)


def count(items: list, name: str) -> str:
    return f"{len(items)} {name}{'' if len(items) == 1 else 's'}"


def uploaded(revision: dict) -> None:
    """What was uploaded, and what the app did with it on its own."""
    draft = " as a draft" if revision["status"] == "draft" else ""
    old, new = revision["old_notice"], revision["new_notice"]
    if revision.get("found_on_page"):
        add(revision, APP, f"Found {new['file_name']} on the notice page, and compared it with {old['file_name']}")
    else:
        add(revision, office(revision), f"Uploaded {new['file_name']}{draft}, to compare with {old['file_name']}")
    waiting = [question for question in revision["questions"] if question["answer"] is None]
    add(revision, APP, f"Found {count(revision['changes'], 'change')} and asked {count(waiting, 'question')}")


def approved(revision: dict, before: set[str]) -> None:
    """`before` are the changes that were already approved, so nothing is written twice."""
    new = [change for change in revision["changes"] if change["status"] == "approved" and change["id"] not in before]
    if new:
        add(revision, office(revision), "Approved: " + ", ".join(field_name(change["field"]) for change in new))


def answered(revision: dict, question: dict) -> None:
    change = next(change for change in revision["changes"] if change["id"] == question["change_id"])
    value = change["resolved_value"]
    if question["answer_type"] == "yes_no":
        answer = str(question["answer"]).capitalize()
    elif value is not None and change["field"] in SHOWN:
        answer = show_value(change["field"], value)
    else:
        answer = str(question["answer"])
    add(revision, office(revision), f"Answered “{question['text']}” with: {answer}")
