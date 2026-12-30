"""Reminds students in the app about tasks that are due within 24 hours or already late.

The office can do it with a button. If it does not, the agent does it, but only once for each task.
A reminder is saved on the task, so the student sees it on the Student tasks page.
Nothing is sent by email or phone. The meaning of "stuck" is in progress.py.
"""

import logging
import time
from datetime import datetime, timedelta

import activity
import progress
import store
from rules import join_words

# One reminder a day for each task, so clicking twice never bothers anyone twice.
WAIT = timedelta(hours=24)
# The agent waits this long after the office last did something with the notice, so it never gets in the way.
OFFICE_TIME = timedelta(minutes=10)
LOOK_AGAIN = 60  # Seconds.

log = logging.getLogger("changeradar")


def run(revision_id: str, by: str = "office") -> dict:
    """Remind every stuck student of this notice. `by` is "office" or "agent". Raises KeyError if the notice does not exist."""
    names = {student["id"]: student["name"] for student in store.load_students()}
    now = progress.current_time()
    sent, already = [], 0
    with store.lock:
        for version in progress.published_versions(store.load(revision_id)):
            new = []
            for task in version["tasks"]:
                if not progress.is_stuck(task, now):
                    continue
                if _was_reminded(task, now, by):
                    already += 1
                    continue
                task.update(reminded_at=now.isoformat(timespec="seconds"), reminded_by=by)
                new.append({"student": names.get(task["student_id"], task["student_id"]), "title": task["title"]})
            if new:
                store.save(version)
                sent += new
        if sent:
            opened = store.load(revision_id)  # Again, because a reminder may just have been saved in it.
            people = join_words(list(dict.fromkeys(item["student"] for item in sent)))
            activity.add(opened, activity.APP if by == "agent" else activity.office(opened), f"Reminded {people}")
            store.save(opened)
    return {"sent": sent, "already": already}


def _was_reminded(task: dict, now: datetime, by: str) -> bool:
    if by == "agent":
        return bool(task.get("reminded_at"))
    # Only the office's own reminders count here, so its button always works after the agent sent one.
    by_office = task.get("reminded_at") and task.get("reminded_by") != "agent"
    return bool(by_office) and now - datetime.fromisoformat(task["reminded_at"]) < WAIT


# The agent


def run_forever() -> None:
    """In the background, for as long as the app is awake."""
    while True:
        time.sleep(LOOK_AGAIN)
        try:
            run_due()
        except Exception:  # One bad check must not stop the next one.
            log.exception("The automatic reminders failed")


def run_due() -> None:
    """Look at every notice of the office once. Students take care of the notices they uploaded themselves."""
    everything = {item["id"]: item for item in store.load_all()}
    published = [item for item in everything.values() if item["status"] == "published" and not item.get("owner")]
    earlier = {item.get("previous_revision_id") for item in published}
    for revision in published:
        if revision["id"] in earlier:
            continue  # The newest version takes its open tasks along.
        if minutes_left(progress.published_versions(revision, everything.__getitem__)) == 0:
            run(revision["id"], "agent")


def minutes_left(versions: list[dict]) -> int | None:
    """How long the office still has before the agent sends the reminders. None if the agent has nobody to remind."""
    now = progress.current_time()
    if not any(progress.is_stuck(task, now) and not _was_reminded(task, now, "agent") for item in versions for task in item["tasks"]):
        return None
    # The log always has the real time, also when DEMO_NOW is set.
    clicks = [entry["at"] for item in versions for entry in item.get("log", []) if entry["who"] == activity.office(item)]
    if not clicks:
        return 0
    left = datetime.fromisoformat(max(clicks)) + OFFICE_TIME - datetime.now(progress.INDIA)
    return max(0, -(-left // timedelta(minutes=1)))  # Rounded up, so 0 means now.
