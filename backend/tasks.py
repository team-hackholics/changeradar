"""Creates each student's tasks, and handles approving and marking as done.

No AI is used here. A task stays hidden until the office approves every change it needs.
"""

from questions import NotAllowed, show_value
from rules import (
    ELIGIBILITY,
    as_they_are_now,
    deadline_shift,
    find_change,
    is_unclear,
    join_words,
    new_value,
    old_value,
    passes,
    possible_results,
    was_removed,
    was_unclear,
    who_decides,
)


def add_tasks(revision: dict, students: list[dict]) -> dict:
    """Fill in revision["tasks"] and return the revision. This runs again after every answer."""
    students = as_they_are_now(revision, students)
    outcomes = {outcome["student_id"]: outcome["outcome"] for outcome in revision["outcomes"]}
    tasks = [task for student in students for task in _tasks_for(revision, student, outcomes[student["id"]])]

    # A task that a student may have seen is never rewritten. Only hidden ones can still change.
    seen = {task["id"]: task for task in revision.get("tasks", []) if task["status"] != "waiting_approval"}
    revision["tasks"] = [seen.pop(task["id"], task) for task in tasks] + list(seen.values())
    _show_ready_tasks(revision)
    return revision


def approve_changes(revision: dict, change_ids: list[str]) -> None:
    """Approve these changes, and show the tasks that were waiting for them. All or nothing."""
    if revision["status"] == "draft":
        raise NotAllowed("This notice is still a draft. Please publish it first.")
    chosen = [change for change in revision["changes"] if change["id"] in change_ids]
    if any(change["status"] == "needs_answer" for change in chosen):
        raise NotAllowed("Please answer the question first.")
    for change in chosen:
        change["status"] = "approved"
    _show_ready_tasks(revision)


def mark_done(task: dict) -> None:
    if task["status"] == "cancelled":  # The page was still open when a newer version was approved.
        raise NotAllowed("A newer notice changed this task. Please refresh the page to see your tasks now.")
    if task["status"] != "todo":
        raise NotAllowed("Only a task that is still to do can be marked as done.")
    task["status"] = "done"


def _show_ready_tasks(revision: dict) -> None:
    if revision["status"] != "published":
        return
    approved = {change["id"] for change in revision["changes"] if change["status"] == "approved"}
    for task in revision["tasks"]:
        if task["status"] == "waiting_approval" and approved.issuperset(task["needs_changes"]):
            task["status"] = "todo"


# Writing the tasks


def _tasks_for(revision: dict, student: dict, outcome: str) -> list[dict]:
    if outcome == "no_longer_eligible":
        tasks = [_not_eligible_task(revision, student)]
    elif outcome in ("new_task", "newly_eligible"):
        tasks = [_documents_task(revision, student, outcome), _reporting_task(revision, student)]
    else:
        tasks = []  # not_affected, or the office has to decide first
    return [task for task in tasks if task]


def _task(revision, student, change, mentions, kind, title, sentences, due=None) -> dict:
    """`change` is where the source line comes from. `mentions` are all the changes in the text."""
    needs = {item["id"] for item in mentions} | _deciding_changes(revision, student)
    return {
        "id": f"{revision['id']}:{student['id']}:{change['id']}",
        "student_id": student["id"],
        "kind": kind,
        "status": "waiting_approval",
        "replaced_by": None,
        "title": title,
        "detail": " ".join(sentences),
        "due": due,
        "needs_changes": sorted(needs),
        "page": change["new"]["page"],
        "quote": change["new"]["quote"],
    }


def _deciding_changes(revision: dict, student: dict) -> set[str]:
    """The changes that decided this student's outcome. The office must approve these too.

    A changed rule decided nothing only if the notice was clear and the student passes it
    both before and after.
    """
    deciding = set()
    for field in ELIGIBILITY:
        change = find_change(revision, field)
        if change is None:
            continue
        passed_both = all(passes(student, field, get(revision, field)) for get in (old_value, new_value))
        if was_unclear(change) or not passed_both:
            deciding.add(change["id"])
    return deciding


def _documents_task(revision: dict, student: dict, outcome: str) -> dict | None:
    """Upload what is missing, or apply. None if there is nothing to do, or not known yet."""
    deadline = find_change(revision, "deadline")
    documents = find_change(revision, "documents")
    changes = [change for change in (documents, deadline) if change]
    if any(is_unclear(change) for change in changes):
        return None  # The office has not answered yet, so we cannot say what to send or by when.
    needed = new_value(revision, "documents") or []
    due = new_value(revision, "deadline")

    if outcome == "newly_eligible":
        # The first rule that kept this student out before, and does not any more. An applicant can
        # also miss a rule that the office excused them from, and that one never kept them out.
        if student["applied"]:
            field = next(field for field in ELIGIBILITY if was_removed(revision, student, field))
        else:
            field = next(field for field in ELIGIBILITY if not passes(student, field, old_value(revision, field)))
        if field == "branches":
            sentences = [f"{student['branch']} students can now apply."]
        else:
            sentences = [f"The minimum CGPA is now {show_value(field, new_value(revision, field))}, so you can apply."]
        source = find_change(revision, field)
        if student["applied"]:  # Removed by an earlier version, and now back in.
            missing = [item for item in needed if item not in student["submitted"]]
            back = f"The {'list of branches' if field == 'branches' else 'minimum CGPA'} has changed again, so your application counts."
            time = new_value(revision, "reporting_time")
            if time and not find_change(revision, "reporting_time"):
                back += f" Report at {show_value('reporting_time', time)}."  # They may have missed this while they were out.
            if not missing:
                return _task(revision, student, source, [], "info", "You are eligible again", [back])
            title = f"Upload your {join_words(missing)}"
            return _task(revision, student, source, changes, "action", title, [back] + _submit(missing), due)
        title = "Apply for the placement drive"
        return _task(revision, student, source, changes, "action", title, sentences + _submit(needed), due)

    if not changes:
        return None
    added = [item for item in needed if documents and item not in (documents["old"]["value"] or [])]
    shift = deadline_shift(deadline) if deadline else None

    if student["applied"]:
        missing = [item for item in needed if item not in student["submitted"]]
        if not missing:
            return None
        if set(missing) <= set(added):
            count = "one more document" if len(missing) == 1 else f"{len(missing)} more documents"
            sentences = [f"You have already applied, but the placement drive now needs {count}."]
        else:
            sentences = [f"You have already applied, but we still need your {join_words(missing)}."]
        if shift:
            sentences.append(f"The deadline is {'also ' if documents else ''}{shift}.")
        title = f"Upload your {join_words(missing)}"
    else:
        sentences = ["You can still apply, but the notice has changed."]
        if shift:
            sentences.append(f"The deadline is {shift}.")
        if added:
            sentences.append(f"The {join_words(added)} {'is' if len(added) == 1 else 'are'} now needed.")
        sentences += _submit(needed)
        title = "Apply for the placement drive"
    return _task(revision, student, changes[0], changes, "action", title, sentences, due)


def _submit(documents: list[str]) -> list[str]:
    return [f"Submit your {join_words(documents)}."] if documents else []


def _reporting_task(revision: dict, student: dict) -> dict | None:
    change = find_change(revision, "reporting_time")
    if change is None or is_unclear(change):
        return None
    time = show_value("reporting_time", new_value(revision, "reporting_time"))
    if was_unclear(change):
        sentence = f"The notice did not give a clear time, so {who_decides(revision)} confirmed this one."
    elif change["old"]["value"]:
        sentence = f"The time was {show_value('reporting_time', change['old']['value'])} before."
    else:
        sentence = "The revised notice gives this time."
    return _task(revision, student, change, [change], "info", f"Report at {time}", [sentence])


def _not_eligible_task(revision: dict, student: dict) -> dict | None:
    # If an earlier version removed this student, that version already gave them this task.
    if any(was_removed(revision, student, field) for field in ELIGIBILITY):
        return None
    stopped_by = [field for field in ELIGIBILITY if possible_results(revision, student, field) == {False}]
    sentences = []
    for field in stopped_by:
        if field == "branches":
            sentences.append(f"{student['branch']} is not included in the revised notice.")
        else:
            minimum = show_value(field, new_value(revision, field))
            sentences.append(f"The minimum CGPA is now {minimum}, and yours is {show_value(field, student['cgpa'])}.")
    if student["applied"]:
        sentences.append(f"{who_decides(revision).capitalize()} confirmed that this also applies to students who have already applied.")
    changes = [find_change(revision, field) for field in stopped_by]
    return _task(revision, student, changes[0], changes, "info", "You are no longer eligible", sentences)
