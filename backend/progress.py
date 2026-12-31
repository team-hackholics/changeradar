"""Works out who has finished, who still has something to do, and who is stuck.

No AI is used here. The meaning of "stuck" is in DATA_FORMAT.md.
"""

import logging
import os
from collections.abc import Callable
from datetime import datetime, timedelta, timezone

import store

INDIA = timezone(timedelta(hours=5, minutes=30))
SOON = timedelta(hours=24)

# The most urgent students come first.
STATES = ["stuck", "todo", "waiting", "finished", "nothing"]

log = logging.getLogger("changeradar")


def demo_date() -> datetime | None:
    """The made-up date in DEMO_NOW, so the demo can show a stuck student. None if it is not set."""
    text = os.getenv("DEMO_NOW", "").strip()
    if not text:
        return None
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        log.warning("DEMO_NOW is not a date, so we use the real one.")
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=INDIA)


def current_time() -> datetime:
    return demo_date() or datetime.now(INDIA)


def is_stuck(task: dict, now: datetime) -> bool:
    """Something to do that is due within 24 hours, or already late."""
    if task["kind"] != "action" or task["status"] != "todo" or not task["due"]:
        return False
    return datetime.fromisoformat(task["due"]) - now <= SOON


def time_left(due: str, now: datetime) -> str:
    """For example "due in 23 hours" or "2 days late"."""
    left = datetime.fromisoformat(due) - now
    hours = int(abs(left).total_seconds() // 3600)
    if hours >= 48:
        amount = f"{hours // 24} days"
    elif hours:
        amount = f"{hours} {'hour' if hours == 1 else 'hours'}"
    else:
        amount = "less than an hour"
    return f"{amount} late" if left < timedelta(0) else f"due in {amount}"


def progress(revision_id: str) -> dict:
    """Every student's state for this notice. Raises KeyError if the notice does not exist."""
    now = current_time()
    versions = published_versions(store.load(revision_id))
    students = [_student(student, versions, now) for student in store.load_students()]
    students.sort(key=lambda student: STATES.index(student["state"]))
    return {"now": now.isoformat(timespec="seconds"), "demo": demo_date() is not None, "students": students}


def published_versions(revision: dict, load: Callable[[str], dict] | None = None) -> list[dict]:
    """This notice and the versions before it, because an older task can still be open."""
    load = load or store.load
    versions = [revision]
    while versions[-1].get("previous_revision_id"):
        versions.append(load(versions[-1]["previous_revision_id"]))
    return [version for version in versions if version["status"] == "published"]


def _student(student: dict, versions: list[dict], now: datetime) -> dict:
    tasks = [task for version in versions for task in version.get("tasks", []) if task["student_id"] == student["id"]]
    actions = [task for task in tasks if task["kind"] == "action"]
    open_question = any(
        outcome["student_id"] == student["id"] and outcome["outcome"] == "office_must_decide"
        for version in versions[:1]  # Only the newest version can still change what happens.
        for outcome in version["outcomes"]
    )
    # The marks and submitted documents are private, so send only what this page needs.
    return {
        "id": student["id"],
        "name": student["name"],
        "state": _state(tasks, actions, open_question, now),
        "open_question": open_question,
        "tasks": [
            {
                "id": task["id"],
                "title": task["title"],
                "status": task["status"],
                "due": task["due"],
                "confirmed_by": task.get("confirmed_by"),
                "stuck": is_stuck(task, now),
                "time_left": time_left(task["due"], now) if task["due"] and task["status"] == "todo" else None,
                "reminded_at": task.get("reminded_at"),
                "reminded_by": task.get("reminded_by", "office") if task.get("reminded_at") else None,
            }
            for task in actions
            if task["status"] != "cancelled"
        ],
    }


def _state(tasks: list[dict], actions: list[dict], open_question: bool, now: datetime) -> str:
    statuses = {task["status"] for task in actions}
    if any(is_stuck(task, now) for task in actions):
        return "stuck"
    if "todo" in statuses:
        return "todo"
    if open_question or "waiting_approval" in statuses:
        return "waiting"
    if "done" in statuses:
        return "finished"
    if any(task["status"] == "waiting_approval" for task in tasks):
        return "waiting"  # Nothing to do, but there is something this student should know.
    return "nothing"
