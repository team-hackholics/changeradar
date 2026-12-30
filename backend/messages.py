"""Emails students about their new tasks and reminders. Brevo sends the emails: https://developers.brevo.com

Anyone may log in to our demo as the office. So we only write to the addresses in STUDENT_EMAILS,
never to one that somebody typed in the app, and we stop after a number of emails a day.

This looks at what is already saved, and sends what each student has not heard yet. So nothing else has to
wait for an email, and one that could not be sent is tried again. The marks and the reason are not in
the email, because they are private. The student sees them in the app.
"""

import logging
import os
import re
import threading
from datetime import datetime, timedelta
from html import escape

import httpx

import activity
import progress
import store
from questions import show_value
from rules import join_words

API = "https://api.brevo.com/v3/smtp/email"
MOST_A_DAY = 60  # The free plan of Brevo has 300.
MOST_TRIES = 3
LOOK_AGAIN = 60  # Seconds. A click in the app wakes us up earlier.
DAY = timedelta(hours=24)
SUBJECTS = {
    "new": "{title}: what changed for you",
    "reminder": "Reminder: {task}",
    "off": "{title}: you do not need to do this any more",
}
INTROS = {
    "new": "Your college changed this notice. This is what it means for you.",
    "reminder": "You have not finished this yet.",
    "off": "The notice changed again, so you can leave this out now.",
}

LOG = {
    "new": "Emailed {people} about what changed for them",
    "reminder": "Emailed a reminder to {people}",
    "off": "Emailed {people} that a task is not needed any more",
}

log = logging.getLogger("changeradar")
_wake = threading.Event()


class TryLater(Exception):
    """The email service is busy or cannot be reached."""


class Refused(Exception):
    """The email service does not accept this email, so trying again does not help."""


def addresses() -> dict[str, str]:
    """From STUDENT_EMAILS, for example "asha:one@example.com, rohan:two@example.com"."""
    pairs = (item.split(":", 1) for item in os.getenv("STUDENT_EMAILS", "").split(",") if ":" in item)
    found = {student.strip().lower(): address.strip() for student, address in pairs}
    return {student: address for student, address in found.items() if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", address)}


def is_on() -> bool:
    return bool(os.getenv("BREVO_API_KEY") and os.getenv("EMAIL_FROM") and addresses())


def wake() -> None:
    _wake.set()


def run_forever() -> None:
    while True:
        _wake.wait(LOOK_AGAIN)
        _wake.clear()
        try:
            send_all()
        except Exception:  # One bad round must not stop the next one.
            log.exception("The emails failed")


def send_all() -> None:
    """Send everything that is waiting. Only one thread calls this, so nothing is sent twice."""
    if not is_on():
        return
    everything = {item["id"]: item for item in store.load_all()}
    today = _sent_today(everything)
    results: dict[tuple[str, str], list[str]] = {}
    for count, (revision_id, student_id, kind, tasks) in enumerate(_waiting(everything)):
        if today + count >= MOST_A_DAY:
            log.warning("No more emails today, because the limit is reached.")
            break
        status = _send_one(revision_id, student_id, kind, tasks)
        line = {"sent": LOG[kind], "failed": "Could not email {people}. It is in the app"}.get(status)
        if line:
            results.setdefault((revision_id, line), []).append(activity.student(student_id))
    for (revision_id, line), names in results.items():  # One line for all of them, so the log stays short.
        with store.lock:
            revision = store.load(revision_id)
            activity.add(revision, activity.APP, line.format(people=join_words(names)))
            store.save(revision)


# What is waiting


def _waiting(everything: dict[str, dict]) -> list[tuple[str, str, str, list[dict]]]:
    """(notice, student, kind, tasks), oldest notice first."""
    found = []
    published = [item for item in everything.values() if item["status"] == "published" and not item.get("owner")]
    fresh = _fresh(published, everything)
    for revision in sorted(published, key=lambda item: int(item["id"].removeprefix("rev"))):
        for student_id in addresses():
            tasks = [task for task in revision["tasks"] if task["student_id"] == student_id]
            told = _told(revision, student_id)
            known = told["new"] | {key.split("|")[0] for key in told["reminder"]}
            off = [task for task in tasks if _is_off(task) and task["id"] in known and task["id"] not in told["off"]]
            still_open = [task for task in tasks if task["status"] == "todo"] if revision["id"] in fresh else []
            reminded = [task for task in still_open if task.get("reminded_at") and _key("reminder", task) not in told["reminder"]]
            finished = all(change["status"] == "approved" for change in revision["changes"])  # One email, not one for each click.
            new = [task for task in still_open if finished and task["id"] not in known and task not in reminded]
            found += [
                (revision["id"], student_id, kind, chosen)
                for kind, chosen in (("off", off), ("new", new), ("reminder", reminded))
                if chosen
            ]
    return found


def _is_off(task: dict) -> bool:
    """Cancelled without a new task in its place. If there is one, the email about the new task is enough."""
    return task["kind"] == "action" and task["status"] == "cancelled" and task["replaced_by"] is None


def _fresh(published: list[dict], everything: dict[str, dict]) -> set[str]:
    """Notices with something in the log since yesterday, and the versions before them. Nobody wants an email about old news."""
    now, fresh = datetime.now(progress.INDIA), set()
    for revision in published:
        entries = revision.get("log")
        if entries and now - datetime.fromisoformat(entries[-1]["at"]) < DAY:
            fresh |= {item["id"] for item in progress.published_versions(revision, everything.__getitem__)}
    return fresh


def _key(kind: str, task: dict) -> str:
    """A task can get a second reminder, so that one needs more than the id."""
    return f"{task['id']}|{task.get('reminded_at')}|{task.get('reminded_by')}" if kind == "reminder" else task["id"]


def _told(revision: dict, student_id: str) -> dict[str, set[str]]:
    told = {"new": set(), "reminder": set(), "off": set()}
    for message in revision.get("messages", []):
        if message["student_id"] == student_id and message["status"] != "later":
            told[message["kind"]] |= set(message["tasks"])
    return told


def _sent_today(everything: dict[str, dict]) -> int:
    since = datetime.now(progress.INDIA) - DAY
    return sum(
        message["tries"]
        for revision in everything.values()
        for message in revision.get("messages", [])
        if datetime.fromisoformat(message["at"]) > since
    )


# Sending


def _send_one(revision_id: str, student_id: str, kind: str, tasks: list[dict]) -> str | None:
    """What happened: sent, later or failed. None if there was nothing to send any more."""
    keys = [_key(kind, task) for task in tasks]
    with store.lock:  # Write it down first. If we stop in the middle, the student gets no email instead of two.
        revision = store.load(revision_id)
        now = {task["id"]: task["status"] for task in revision["tasks"]}
        if revision["status"] != "published" or any(now.get(task["id"]) != task["status"] for task in tasks):
            return None  # Something changed in the meantime. The next round looks again.
        message = _message(revision, student_id, kind, keys)
        message.update(status="sending", tries=message["tries"] + 1, at=datetime.now(progress.INDIA).isoformat(timespec="seconds"))
        store.save(revision)

    name = activity.student(student_id)
    subject, body = write(revision["title"], name, kind, tasks)
    try:
        _post(addresses()[student_id], name, subject, body)
        status = "sent"
    except TryLater:
        status = "later" if message["tries"] < MOST_TRIES else "failed"
    except Refused as error:
        log.warning("The email service refused an email: %s", error)
        status = "failed"

    with store.lock:
        revision = store.load(revision_id)
        _message(revision, student_id, kind, keys)["status"] = status
        store.save(revision)
    return status


def _message(revision: dict, student_id: str, kind: str, keys: list[str]) -> dict:
    """The line in the notice about this email. It has no address, only the student's id."""
    messages = revision.setdefault("messages", [])
    for message in messages:
        if (message["student_id"], message["kind"], message["tasks"]) == (student_id, kind, keys):
            return message
    messages.append({"student_id": student_id, "kind": kind, "tasks": keys, "status": "later", "tries": 0, "at": ""})
    return messages[-1]


def write(title: str, name: str, kind: str, tasks: list[dict]) -> tuple[str, str]:
    """The subject and the text. Everything from a notice is escaped, because anyone can upload a PDF."""
    subject = " ".join(SUBJECTS[kind].format(title=title, task=tasks[0]["title"]).split())[:150]
    cards = "".join(_card(task, kind) for task in tasks)
    link = _website() + "/student-tasks"
    demo = " This is a demo with made-up students." if progress.demo_date() else ""
    return subject, f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"></head>
<body style="margin:0;padding:24px 12px;background:#eef2f7;font-family:Arial,sans-serif;color:#1f2a44">
<div style="max-width:560px;margin:auto">
<p style="margin:0 0 14px;font-size:18px;font-weight:bold;color:#0f766e">ChangeRadar</p>
<div style="background:#ffffff;border-radius:14px;padding:24px">
<p style="margin:0 0 4px">Hello {escape(name)},</p>
<h1 style="margin:0 0 10px;font-size:21px">{escape(title)}</h1>
<p style="margin:0 0 18px">{INTROS[kind]}</p>
{cards}
<a href="{escape(link)}" style="display:inline-block;margin-top:6px;padding:12px 20px;border-radius:10px;background:#0f766e;color:#ffffff;text-decoration:none;font-weight:bold">Open my tasks</a>
</div>
<p style="margin:14px 4px 0;font-size:12px;color:#5b6780">The app also shows why this is for you.{demo}</p>
</div></body></html>"""


def _card(task: dict, kind: str) -> str:
    due = f'<p style="margin:4px 0 0">Do this by <strong>{show_value("deadline", task["due"])}</strong></p>' if task["due"] and kind != "off" else ""
    quote = (
        f'<p style="margin:8px 0 0;color:#5b6780;font-style:italic">From the notice: “{escape(task["quote"])}”</p>'
        if task["quote"] and kind != "off"
        else ""
    )
    return (
        '<div style="margin:0 0 14px;padding:12px 14px;border-left:4px solid #0f766e;background:#f3f7f8">'
        f"<strong>{escape(task['title'])}</strong>{due}{quote}</div>"
    )


def _website() -> str:
    links = [url.strip().rstrip("/") for url in os.getenv("FRONTEND_URLS", "").split(",") if url.strip()]
    return links[0] if links else "http://localhost:5173"


def _post(address: str, name: str, subject: str, body: str) -> None:
    data = {
        "sender": {"name": "ChangeRadar", "email": os.getenv("EMAIL_FROM")},
        "to": [{"email": address, "name": name}],
        "subject": subject,
        "htmlContent": body,
    }
    try:
        reply = httpx.post(API, json=data, headers={"api-key": os.getenv("BREVO_API_KEY", ""), "accept": "application/json"}, timeout=20)
    except httpx.HTTPError as error:
        raise TryLater from error
    if reply.status_code == 429 or reply.status_code >= 500:
        raise TryLater
    if not reply.is_success:
        try:
            code = str(reply.json().get("code"))
        except ValueError:
            code = "no reason given"
        raise Refused(f"{reply.status_code} {code}")  # Only the code, because the full text can repeat the address.
