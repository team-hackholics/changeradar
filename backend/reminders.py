"""Reminds students in the app about tasks that are due within 24 hours or already late.

A reminder is saved on the task, so the student sees it on the Student tasks page.
Nothing is sent by email or phone. The meaning of "stuck" is in progress.py.
"""

from datetime import datetime, timedelta

import activity
import progress
import store
from rules import join_words

# One reminder a day for each task, so clicking twice never bothers anyone twice.
WAIT = timedelta(hours=24)


def run(revision_id: str) -> dict:
    """Remind every stuck student of this notice. Raises KeyError if the notice does not exist."""
    names = {student["id"]: student["name"] for student in store.load_students()}
    now = progress.current_time()
    sent, already = [], 0
    with store.lock:
        for version in progress.published_versions(store.load(revision_id)):
            new = []
            for task in version["tasks"]:
                if not progress.is_stuck(task, now):
                    continue
                if _was_reminded(task, now):
                    already += 1
                    continue
                task["reminded_at"] = now.isoformat(timespec="seconds")
                new.append({"student": names.get(task["student_id"], task["student_id"]), "title": task["title"]})
            if new:
                store.save(version)
                sent += new
        if sent:
            opened = store.load(revision_id)  # Again, because a reminder may just have been saved in it.
            people = join_words(list(dict.fromkeys(item["student"] for item in sent)))
            activity.add(opened, activity.office(opened), f"Reminded {people}")
            store.save(opened)
    return {"sent": sent, "already": already}


def _was_reminded(task: dict, now: datetime) -> bool:
    return bool(task.get("reminded_at")) and now - datetime.fromisoformat(task["reminded_at"]) < WAIT
