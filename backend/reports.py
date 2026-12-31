"""Report a mistake: a student says that a result is wrong, and the office decides with the proof in front of it.

1. The rules work out the result of this student again.
2. We put each line of the notice next to the student's own details. This is the proof.
3. The office reads both and answers. A report never changes a result by itself.

No AI is used here, so what a student writes never leaves our backend.
A report is saved inside its notice, in revision["reports"].
"""

import copy
from datetime import datetime

import activity
import extra_rules
import store
from progress import INDIA
from questions import NotAllowed, show_value
from rules import add_outcomes, as_they_are_now, eligibility, find_change, join_words, new_value, notice_type, passes

LONGEST = 300  # Letters, for the student and for the office.
KINDS = {"details": "my details are wrong", "notice": "the notice was read wrong", "other": "something else"}
DECISIONS = {"right": "the result is right", "wrong": "something is wrong"}


class BadReport(Exception):
    """The message says what is missing."""


def results(student_id: str) -> list[dict]:
    """The notices this student can report, newest first, each with their own result.

    Only when every change is approved. Before that the office is still busy with it, and nothing is final.
    """
    found = []
    for revision in _finished_notices():
        if outcome := _outcome(revision, student_id):
            reason = _with_finished(revision, student_id, outcome["reason"])
            found.append({"id": revision["id"], "title": revision["title"], "reason": reason})
    return found


def of_student(student_id: str) -> list[dict]:
    """Everything this student reported, newest first."""
    return sorted(
        (item for item in _all_reports() if item["student_id"] == student_id), key=lambda item: item["at"], reverse=True
    )


def waiting() -> list[dict]:
    """What the office must still answer, about every notice. The oldest is first."""
    return sorted((item for item in _all_reports() if item["decision"] is None), key=lambda item: item["at"])


def add(revision: dict, student_id: str, kind: str, text: str) -> dict:
    """Check the case again and save the report in the notice. The caller saves the notice."""
    if revision["id"] not in [item["id"] for item in results(student_id)]:
        raise NotAllowed("This notice has no final result for you. Please refresh the page.")
    if kind not in KINDS:
        raise BadReport("Please choose what is wrong.")
    text = _clean(text)
    if not text:
        raise BadReport("Please write what is wrong.")
    if _open_report(revision, student_id):
        raise NotAllowed("You already reported this. Please wait for the office to answer.")

    report = {
        "student_id": student_id,
        "kind": kind,
        "text": text,
        "at": _now(),
        **check_again(revision, student_id),
        "decision": None,  # "right" or "wrong", once the office has answered.
        "reply": "",
        "answered_at": None,
    }
    revision.setdefault("reports", []).append(report)
    activity.add(revision, activity.student(student_id), f"Reported a mistake: {KINDS[kind]}")
    found = "the same as before" if report["same"] else "different now"
    activity.add(revision, activity.APP, f"Worked out the result of {activity.student(student_id)} again: {found}")
    return _with_names(revision, report)


def answer(revision: dict, student_id: str, decision: str, reply: str) -> dict:
    """The office's answer to the open report of this student. The caller saves the notice."""
    report = _open_report(revision, student_id)
    if not report:
        raise NotAllowed("This report was already answered. Please refresh the page.")
    if decision not in DECISIONS:
        raise BadReport("Please choose if the result is right.")
    reply = _clean(reply)
    if decision == "wrong" and not reply:
        raise BadReport("Please tell the student what happens next.")
    report.update(decision=decision, reply=reply, answered_at=_now())
    activity.add(revision, "Office", f"Answered the report of {activity.student(student_id)}: {DECISIONS[decision]}")
    return _with_names(revision, report)


# Checking the case again


def check_again(revision: dict, student_id: str) -> dict:
    """The result worked out from the start, and the proof behind it."""
    student = next(item for item in store.load_students() if item["id"] == student_id)
    fresh = add_outcomes(copy.deepcopy(revision), [student])["outcomes"][0]
    before = _outcome(revision, student_id)
    return {
        "reason": _with_finished(revision, student_id, fresh["reason"]),
        # "Not affected" can mean "can still apply" or "could never apply", so the reason must be the same too.
        "same": (fresh["outcome"], fresh["reason"]) == (before["outcome"], before["reason"]),
        "checks": _checks(revision, _with_sent(revision, as_they_are_now(revision, [student])[0])),
    }


def _has_finished(revision: dict, student_id: str) -> bool:
    """An exam can have two tasks, the form and the fee. Then both must be done."""
    theirs = [task for task in revision["tasks"] if task["student_id"] == student_id and task["kind"] == "action"]
    statuses = {task["status"] for task in theirs}
    return "done" in statuses and "todo" not in statuses


def _with_finished(revision: dict, student_id: str, reason: str) -> str:
    """The reason is from the day of the notice, so "the marksheet is missing" needs one more sentence."""
    return f"{reason} The task for this is finished now." if _has_finished(revision, student_id) else reason


def _with_sent(revision: dict, student: dict) -> dict:
    """The student may have finished the task of this notice too. Then its documents are in."""
    if notice_type(revision) == "exam" or not _has_finished(revision, student["id"]):
        return student
    sent = student["submitted"] + (new_value(revision, "documents") or [])
    return {**student, "applied": True, "submitted": list(dict.fromkeys(sent))}


def _checks(revision: dict, student: dict) -> list[dict]:
    """One line for each detail of the notice, next to what we know about the student."""
    fields = {change["field"] for change in revision["changes"]} | set(revision.get("unchanged", {}))
    checks = []
    for field in [name for name in activity.FIELDS if name in fields] + sorted(filter(extra_rules.is_extra, fields)):
        change, value = find_change(revision, field), new_value(revision, field)
        if value is None:
            continue  # The notice does not mention it.
        line = change["new"] if change else (revision.get("fields") or {}).get(field) or {}
        yours, fits = _student_side(revision, student, field, value)
        checks.append(
            {
                "field": field,
                "value": extra_rules.for_students(value),
                "confirmed": bool(change) and change["resolved_value"] is not None,  # The office's answer, not the notice's.
                "quote": line.get("quote") or "",
                "page": line.get("page"),
                "yours": yours,  # null if this detail is the same for everyone, like the hall.
                "fits": fits,
            }
        )
    return checks


def _student_side(revision: dict, student: dict, field: str, value) -> tuple[str | None, bool | None]:
    if field == "documents":
        if not student["applied"]:
            return "Not applied yet", None
        sent = student["submitted"]
        return f"Sent {join_words(sent)}" if sent else "Nothing sent yet", set(sent).issuperset(value)
    if field not in eligibility(revision):
        return None, None
    fits = passes(student, field, value)
    if extra_rules.is_extra(field):
        return "Meets the rule" if fits else "Does not meet the rule", fits
    if field == "max_income":  # Income is private, so do not repeat the student's own number.
        return "Within the limit" if fits else "Above the limit", fits
    if field == "min_cgpa":
        return show_value(field, student["cgpa"]), fits
    return student["branch"] if field == "branches" else join_words(student["subjects"]), fits


# Reading the notices


def _finished_notices() -> list[dict]:
    """The office's notices with every change approved, without the ones a newer version replaced. Newest first."""
    finished = [
        revision
        for revision in store.load_all()
        if revision["status"] == "published"
        and not revision.get("owner")  # A student confirms their own upload, so there is no office to ask.
        and all(change["status"] == "approved" for change in revision["changes"])
    ]
    replaced = {revision["previous_revision_id"] for revision in finished}
    newest = [revision for revision in finished if revision["id"] not in replaced]
    return sorted(newest, key=lambda revision: int(revision["id"].removeprefix("rev")), reverse=True)


def _all_reports() -> list[dict]:
    return [
        _with_names(revision, report)
        for revision in store.load_all()
        if revision["status"] == "published"  # Not from an old copy of the sample.
        for report in revision.get("reports", [])
    ]


def _with_names(revision: dict, report: dict) -> dict:
    name = activity.student(report["student_id"])
    return {**report, "revision_id": revision["id"], "notice": revision["title"], "student": name}


def _open_report(revision: dict, student_id: str) -> dict | None:
    """At most one for each student and notice, so the office never gets the same case twice."""
    for report in revision.get("reports", []):
        if report["student_id"] == student_id and report["decision"] is None:
            return report
    return None


def _outcome(revision: dict, student_id: str) -> dict | None:
    return next((item for item in revision["outcomes"] if item["student_id"] == student_id), None)


def _clean(text: str) -> str:
    text = " ".join(text.split())
    if len(text) > LONGEST:
        raise BadReport(f"Please use {LONGEST} letters or fewer.")
    return text


def _now() -> str:
    return datetime.now(INDIA).isoformat(timespec="seconds")
