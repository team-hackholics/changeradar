"""What the two home pages show: the office's view of the agent, and one student's own summary.

Nothing is decided or saved here. Every line is worked out from what the other files already saved,
so the agent panel can never show a step that did not happen.
"""

from datetime import datetime

import activity
import progress
import reminders
import store
import upload
import watch
from extra_rules import for_students
from rules import join_words

PROFILE = ["name", "branch", "cgpa", "applied", "submitted", "subjects", "scholarship"]  # Never the family income.
MOST_NEWS = 20


def office() -> dict:
    """Every notice of the office, newest first, with the agent's steps for each."""
    everything = store.load_all()
    now = progress.current_time()
    notices = [item for item in everything if not item.get("owner") and item["status"] != "archived"]
    shown = [_office_notice(item, everything, now) for item in _newest_first(notices)]
    return {**_clock(now), "notices": shown, "news": _news(notices), "watch": watch.status(everything)}


def _news(notices: list[dict]) -> list[dict]:
    """What the agent and the students did, newest first. The office knows what it did itself."""
    lines = [
        {"id": item["id"], "title": item["title"], **entry}
        for item in notices
        for entry in item.get("log", [])
        if entry["who"] != activity.office(item)
    ]
    lines.reverse()  # Two lines can have the same time, and the later one comes first.
    return sorted(lines, key=lambda line: line["at"], reverse=True)[:MOST_NEWS]


def student(student_id: str) -> dict:
    """Raises KeyError if the student does not exist. Shows only what the office has approved completely."""
    person = next((item for item in store.load_students() if item["id"] == student_id), None)
    if not person:
        raise KeyError(student_id)
    everything = store.load_all()
    now = progress.current_time()
    # A student's own notice counts too, until the office has decided about the same one.
    theirs = [
        item
        for item in everything
        if item["status"] == "published" and item.get("owner") in (None, student_id) and not _replaced(item, everything)
        if not (item.get("owner") and upload.office_has_decided(item, everything))
    ]
    visible = [
        _student_task(task, item, now)
        for item in everything
        if item["status"] == "published"
        for task in upload.tasks_that_count(item, everything)
        if task["student_id"] == student_id and task["status"] in ("todo", "done")
    ]
    visible.sort(key=lambda task: (task["status"] == "done", task["kind"] == "info", task["due"] or "9999"))
    return {
        **_clock(now),
        "student": {key: person.get(key) for key in PROFILE},
        "tasks": visible,
        "notices": [_student_notice(item, student_id) for item in _newest_first(theirs) if _all_approved(item)],
    }


def _clock(now: datetime) -> dict:
    return {"now": now.isoformat(timespec="seconds"), "demo": progress.demo_date() is not None}


def _newest_first(revisions: list[dict]) -> list[dict]:
    return sorted(revisions, key=lambda item: int(item["id"].removeprefix("rev")), reverse=True)


def _all_approved(revision: dict) -> bool:
    return all(change["status"] == "approved" for change in revision["changes"])


def _replaced(revision: dict, everything: list[dict]) -> bool:
    """A newer version counts once it is published and completely approved."""
    return any(
        item.get("previous_revision_id") == revision["id"] and item["status"] == "published" and _all_approved(item)
        for item in everything
    )


# The office


def _office_notice(revision: dict, everything: list[dict], now: datetime) -> dict:
    students = progress.progress(revision["id"])["students"] if revision["status"] == "published" else []
    unread = _not_reminded(revision, students, now)
    agent_in = None  # Minutes until the agent sends the reminders itself.
    if unread:
        by_id = {item["id"]: item for item in everything}
        agent_in = reminders.minutes_left(progress.published_versions(revision, by_id.__getitem__))
    replaced = _replaced(revision, everything)
    reported = _waiting_reports(revision)
    return {
        "id": revision["id"],
        "title": revision["title"],
        "notice_type": revision.get("notice_type", "placement"),
        "file_name": revision["new_notice"]["file_name"],
        "status": revision["status"],
        "replaced": replaced,
        "changes": len(revision["changes"]),
        "questions": len(_open_questions(revision)),
        "stuck": sum(item["state"] == "stuck" for item in students),
        "reports": len(reported),
        # A student still waits for an answer when a newer version has replaced this one.
        "needs": "report" if reported else None if replaced else _needs(revision, unread),
        "steps": [
            _compare(revision),
            _decide(revision),
            _ask(revision),
            _act(revision),
            _follow_up(revision, students, unread, agent_in, reported),
        ],
    }


def _open_questions(revision: dict) -> list[dict]:
    return [question for question in revision["questions"] if question["answer"] is None]


def _waiting_reports(revision: dict) -> list[str]:
    """Names of the students who reported a mistake and have no answer yet."""
    if revision["status"] != "published":
        return []
    return [activity.student(report["student_id"]) for report in revision.get("reports", []) if report["decision"] is None]


def _not_reminded(revision: dict, students: list[dict], now: datetime) -> list[str]:
    """Names of stuck students with a task that nobody has reminded them about in the last day."""
    late = [
        student["name"]
        for student in students
        for task in student["tasks"]
        if task["stuck"] and not (task["reminded_at"] and now - datetime.fromisoformat(task["reminded_at"]) < progress.SOON)
    ]
    return list(dict.fromkeys(late))


def _needs(revision: dict, unread: list[str]) -> str | None:
    """The one thing the office should do next."""
    if revision["status"] == "draft":
        return "publish"
    if _open_questions(revision):
        return "answer"
    if not _all_approved(revision):
        return "approve"
    return "remind" if unread else None


def _step(name: str, state: str, text: str) -> dict:
    """`state` is done, now (the agent is busy with it), you (it waits for the office) or later."""
    return {"name": name, "state": state, "text": text}


def _compare(revision: dict) -> dict:
    old, new = revision["old_notice"]["file_name"], revision["new_notice"]["file_name"]
    start = f"Found {new} on the notice page, compared it with {old}" if revision.get("found_on_page") else f"Read {old} and {new}"
    return _step("Compare", "done", f"{start}, and found {activity.count(revision['changes'], 'change')}.")


def _decide(revision: dict) -> dict:
    outcomes = revision["outcomes"]
    if not outcomes:
        return _step("Decide", "later", "Cannot work out who this affects yet.")
    affected = sum(item["outcome"] != "not_affected" for item in outcomes)
    text = f"Checked {activity.count(outcomes, 'student')} with fixed rules. {affected} of them "
    return _step("Decide", "done", text + ("is affected." if affected == 1 else "are affected."))


def _ask(revision: dict) -> dict:
    waiting = _open_questions(revision)
    if waiting:
        fields = {change["id"]: change["field"] for change in revision["changes"]}
        names = [activity.field_name(fields[question["change_id"]]) for question in waiting]
        return _step("Ask", "you", f"Not sure about the {join_words(names)}. It asks you instead of guessing.")
    if revision["questions"]:
        answers = activity.count(revision["questions"], "answer")
        return _step("Ask", "done", f"Got {answers} from you, and worked everything out again.")
    return _step("Ask", "done", "Every line was clear, so there was nothing to ask.")


def _act(revision: dict) -> dict:
    def people(*statuses: str) -> set[str]:
        return {task["student_id"] for task in revision["tasks"] if task["status"] in statuses}

    has, waits = people("todo", "done"), people("waiting_approval")
    if revision["status"] == "draft":
        return _step("Act", "you", "Holds everything back until you publish this draft.")
    if not _all_approved(revision):
        text = f"Prepared the tasks of {activity.count(waits, 'student')}, and waits for your approval."
        return _step("Act", "you", text if waits else "Waits for you to approve the changes.")
    if not has:
        return _step("Act", "done", "No student had to do or know anything new.")
    return _step("Act", "done", f"Gave {activity.count(has, 'student')} their own tasks, with the source line.")


def _follow_up(revision: dict, students: list[dict], unread: list[str], agent_in: int | None, reported: list[str]) -> dict:
    if reported:
        text = f"{join_words(reported)} reported a mistake. It worked out the result again, and waits for your answer."
        return _step("Follow up", "you", text)
    stuck = [student["name"] for student in students if student["state"] == "stuck"]
    busy = [student["name"] for student in students if student["state"] == "todo"]
    if unread:
        offer = {None: "Send a reminder.", 0: "The agent reminds them in a moment."}.get(
            agent_in, f"Send a reminder, or the agent does it in about {agent_in} {'minute' if agent_in == 1 else 'minutes'}."
        )
        return _step("Follow up", "you", f"{join_words(unread)} must finish within 24 hours or are late. {offer}")
    if stuck:
        by_agent = any(task["stuck"] and task["reminded_by"] == "agent" for student in students for task in student["tasks"])
        how = " without a click" if by_agent else ""
        return _step("Follow up", "now", f"Reminded {join_words(stuck)}{how}, and keeps watching the deadline.")
    if busy:
        return _step("Follow up", "now", f"Watches the deadline of {join_words(busy)}.")
    if any(student["state"] == "finished" for student in students):
        return _step("Follow up", "done", "Everyone has finished.")
    if revision["status"] == "published" and _all_approved(revision):
        return _step("Follow up", "done", "Nobody has anything to finish.")
    return _step("Follow up", "later", "Starts when students get their tasks.")


# One student


def _student_task(task: dict, revision: dict, now: datetime) -> dict:
    change_id = task["id"].split(":")[2]  # rev1:asha:c_documents
    change = next((item for item in revision["changes"] if item["id"] == change_id), None)
    open_with_date = task["due"] and task["status"] == "todo"
    return {
        "id": task["id"],
        "title": task["title"],
        "kind": task["kind"],
        "status": task["status"],
        "notice": revision["title"],
        "quote": task["quote"],
        "before": change["old"]["quote"] if change else "",
        "time_left": progress.time_left(task["due"], now) if open_with_date else None,
        "stuck": progress.is_stuck(task, now),
        "due": task["due"],
        "confirmed_by": task.get("confirmed_by"),
    }


def _student_notice(revision: dict, student_id: str) -> dict:
    outcome = next((item for item in revision["outcomes"] if item["student_id"] == student_id), None)
    return {
        "id": revision["id"],
        "title": revision["title"],
        "notice_type": revision.get("notice_type", "placement"),
        "own": bool(revision.get("owner")),
        "outcome": outcome["outcome"] if outcome else None,
        "reason": outcome["reason"] if outcome else "",
        "changes": [
            {
                "field": change["field"],
                "old": for_students(change["old"]["value"]),
                "new": for_students(change["new"]["value"] if change["resolved_value"] is None else change["resolved_value"]),
            }
            for change in revision["changes"]
        ],
    }
