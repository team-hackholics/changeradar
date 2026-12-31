"""Creates each student's tasks, and handles approving and marking as done.

No AI is used here. A task stays hidden until the office approves every change it needs.
"""

import extra_rules
from questions import NotAllowed, show_value
from rules import (
    NOTICE_TYPES,  # noqa: F401  (upload.py reads it: we can write tasks for the same types that rules.py knows)
    as_they_are_now,
    deadline_shift,
    eligibility,
    exam_fee,
    exam_state,
    find_change,
    form_deadline,
    has_finished,
    is_unclear,
    join_words,
    new_value,
    notice_type,
    old_value,
    passes,
    possible_results,
    value_before,
    was_removed,
    was_unclear,
    who_decides,
)

WHAT = {"placement": "placement drive", "scholarship": "scholarship"}
# In the order that a student reads them.
EXAM_FACTS = {"subject": "subject", "exam_time": "exam time", "hall": "hall", "reporting_time": "reporting time"}
LIMITS = {"min_cgpa": "minimum CGPA", "max_income": "family income limit"}


def add_tasks(revision: dict, students: list[dict]) -> dict:
    """Fill in revision["tasks"] and return the revision. This runs again after every answer."""
    students = as_they_are_now(revision, students)
    outcomes = {outcome["student_id"]: outcome["outcome"] for outcome in revision["outcomes"]}
    tasks = [task for student in students for task in _tasks_for(revision, student, outcomes[student["id"]])]

    # A task that a student may have seen is never rewritten. Only hidden ones can still change.
    seen = {task["id"]: task for task in revision.get("tasks", []) if task["status"] != "waiting_approval"}
    revision["tasks"] = [seen.pop(task["id"], task) for task in tasks] + list(seen.values())
    show_ready_tasks(revision)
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
    show_ready_tasks(revision)


def mark_done(task: dict, by_office: bool = False) -> None:
    if task.get("confirmed_by") == "office" and not by_office:
        raise NotAllowed("Only the office can mark the fee as paid.")
    if task["status"] == "cancelled":  # The page was still open when a newer version was approved.
        raise NotAllowed("A newer notice changed this task. Please refresh the page to see your tasks now.")
    if task["status"] != "todo":
        raise NotAllowed("Only a task that is still to do can be marked as done.")
    task["status"] = "done"


def show_ready_tasks(revision: dict) -> None:
    if revision["status"] != "published":
        return
    approved = {change["id"] for change in revision["changes"] if change["status"] == "approved"}
    for task in revision["tasks"]:
        if task["status"] == "waiting_approval" and approved.issuperset(task["needs_changes"]):
            task["status"] = "todo"


# Writing the tasks


def _tasks_for(revision: dict, student: dict, outcome: str) -> list[dict]:
    if notice_type(revision) == "exam":
        return _exam_tasks(revision, student)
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
    for field in eligibility(revision):
        change = find_change(revision, field)
        if change is None:
            continue
        passed_both = all(passes(student, field, get(revision, field)) for get in (old_value, new_value))
        if was_unclear(change) or not passed_both:
            deciding.add(change["id"])
    return deciding


def _documents_task(revision: dict, student: dict, outcome: str) -> dict | None:
    """Upload what is missing, or apply. None if there is nothing to do, or not known yet."""
    what = WHAT[notice_type(revision)]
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
            field = next(field for field in eligibility(revision) if was_removed(revision, student, field))
        else:
            field = next(field for field in eligibility(revision) if not passes(student, field, old_value(revision, field)))
        rule, value = LIMITS.get(field), new_value(revision, field)
        if field == "branches":
            sentences = [f"{student['branch']} students can now apply."]
        elif extra_rules.is_extra(field):
            sentences = [f"The rule “{extra_rules.quote(revision, field)}” does not stop you any more, so you can apply."]
        elif value is None:
            sentences = [f"There is no {rule} any more, so you can apply."]
        else:
            sentences = [f"The {rule} is now {show_value(field, value)}, so you can apply."]
        source = find_change(revision, field)
        if student["applied"]:  # Removed by an earlier version, and now back in.
            missing = [item for item in needed if item not in student["submitted"]]
            if extra_rules.is_extra(field):
                rule = f"rule “{extra_rules.quote(revision, field)}”"
            back = f"The {rule or 'list of branches'} has changed again, so your application counts."
            time = revision["unchanged"].get("reporting_time")
            if time:
                back += f" Report at {show_value('reporting_time', time)}."  # They may have missed this while they were out.
            if not missing:
                return _task(revision, student, source, [], "info", f"You are eligible {_for(revision)}again", [back])
            title = f"Upload your {join_words(missing)}"
            return _task(revision, student, source, changes, "action", title, [back] + _submit(missing), due)
        title = f"Apply for the {what}"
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
            sentences = [f"You have already applied, but the {what} now needs {count}."]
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
        title = f"Apply for the {what}"
    return _task(revision, student, changes[0], changes, "action", title, sentences, due)


def _for(revision: dict) -> str:
    """A student can have more than one notice open, so say which one this is about. Placement is the usual one."""
    return "" if notice_type(revision) == "placement" else f"for the {WHAT[notice_type(revision)]} "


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


def _exam_tasks(revision: dict, student: dict) -> list[dict]:
    """Things to know, and then the form and the fee. Each fact is its own task, so it keeps its own source line."""
    state = exam_state(revision, student)
    if state in ("never", "unknown"):
        return []
    subject = new_value(revision, "subject")
    if state == "has":
        facts = [_exam_fact(revision, student, field, subject) for field in EXAM_FACTS]
        return [task for task in facts if task] + _form_tasks(revision, student, subject)

    # The first rule that this student meets in only one of the two notices.
    field = next(
        field
        for field in eligibility(revision)
        if passes(student, field, value_before(revision, field)) != passes(student, field, new_value(revision, field))
    )
    change = find_change(revision, field)
    if state == "left":
        old_subject = value_before(revision, "subject")
        title = f"You no longer have the {old_subject} exam" if old_subject else "You no longer have this exam"
        if field == "subject":
            why = f"The exam is now about {subject}, and you do not take it."
        else:
            why = f"{student['branch']} is not included in the revised notice."
        return [_task(revision, student, change, [change], "info", title, [why])]

    title = f"You now have the {subject} exam" if subject else "You now have this exam"
    why = f"The exam is now about {subject}." if field == "subject" else f"{student['branch']} students now have this exam."
    # The old notice was not for this student, so tell them every fact, not only the changed ones.
    facts = [_exam_fact(revision, student, name, subject, is_new=True) for name in EXAM_FACTS if name != "subject"]
    return [_task(revision, student, change, [change], "info", title, [why])] + [task for task in facts if task] + _form_tasks(revision, student, subject)


def _exam_fact(revision: dict, student: dict, field: str, subject: str | None, is_new: bool = False) -> dict | None:
    """One fact, for example "Your exam is now in Hall B". None if it did not change or is not clear yet."""
    change, value = find_change(revision, field), new_value(revision, field)
    if value is None or (change is None and not is_new):
        return None
    before = change["old"]["value"] if change else None
    if field == "subject" and before and before.lower() == value.lower():
        return None  # The office said that the subject is still the same.

    name = EXAM_FACTS[field]
    now = "now " if before and before != value and not is_new else ""
    shown = show_value(field, value)
    title = {
        "subject": f"Your exam is now about {shown}",
        "exam_time": f"Your exam is {now}on {shown}",
        "hall": f"Your exam is {now}in {shown}",
        "reporting_time": f"Report at {shown}",
    }[field]
    sentences = [f"This is about your {subject} exam."] if subject and field != "subject" else []
    if change and was_unclear(change) and field != "subject":
        sentences.append(f"The notice did not give a clear {name}, so {who_decides(revision)} confirmed this one.")
    elif now:
        sentences.append(f"The {name} was {show_value(field, before)} before.")
    elif not is_new:
        sentences.append(f"The revised notice gives this {name}.")
    task = _task(revision, student, _source(revision, field), [change] if change else [], "info", title, sentences)
    if field == "exam_time":  # "Add to calendar" needs the date itself. A deadline already has it in `due`.
        task["event"] = {"name": f"{subject} exam" if subject else "Exam", "starts": value}
    return task


def _source(revision: dict, field: str) -> dict:
    """A detail that did not change has no change to point to, so take its line from the new notice."""
    return find_change(revision, field) or {"id": f"c_{field}", "new": revision["fields"][field]}


def _form_tasks(revision: dict, student: dict, subject: str | None) -> list[dict]:
    """Fill the exam form, and pay the fee. Also when neither changed, because the student still has to do both.

    The app never takes the form or the money. The student does both on the college's own site.
    """
    due = form_deadline(revision)
    if not due:
        return []
    about = [f"This is about your {subject} exam."] if subject else []
    deadline, fee = find_change(revision, "deadline"), find_change(revision, "fee")
    tasks = []
    if _is_needed(revision, student, "c_deadline", [deadline]):
        changes = [deadline] if deadline else []
        sentences = about + _why(revision, "deadline") + ["Fill it on the college’s own site, not here."]
        tasks.append(_task(revision, student, _source(revision, "deadline"), changes, "action", "Fill the exam form", sentences, due))

    if (amount := exam_fee(revision)) and _is_needed(revision, student, "c_fee", [deadline, fee]):
        changes = [change for change in (deadline, fee) if change]
        sentences = about + [f"The fee is {show_value('fee', amount)}."] + _why(revision, "fee")
        sentences.append("Pay it on the college’s own site, not here.")
        task = _task(revision, student, _source(revision, "fee"), changes, "action", "Pay the exam fee", sentences, due)
        if not revision.get("owner"):  # In their own copy there is no office, and that copy never counts as a payment.
            task["confirmed_by"] = "office"  # The student cannot finish this one. See fees.py.
        tasks.append(task)
    return tasks


def _is_needed(revision: dict, student: dict, work: str, changes: list[dict | None]) -> bool:
    """Not if it was finished in an earlier version, or if the open task from there is still right."""
    still_open = work in revision.get("earlier", {}).get("open", {}).get(student["id"], [])
    return not has_finished(revision, student, work) and (any(changes) or not still_open)


def _why(revision: dict, field: str) -> list[str]:
    """What is new about the form deadline or the fee, in one sentence. Nothing if it is the same as before."""
    change = find_change(revision, field)
    if change is None:
        return []
    if was_unclear(change):
        name = {"deadline": "form deadline", "fee": "exam fee"}[field]
        return [f"The notice did not give a clear {name}, so {who_decides(revision)} confirmed this one."]
    if field == "deadline":
        shift = deadline_shift(change)
        return [f"The deadline is {shift}."] if shift else []
    before = change["old"]["value"]
    return [f"The exam fee was {show_value(field, before)} before."] if before else []


def _not_eligible_task(revision: dict, student: dict) -> dict | None:
    # If an earlier version removed this student, that version already gave them this task.
    if any(was_removed(revision, student, field) for field in eligibility(revision)):
        return None
    stopped_by = [field for field in eligibility(revision) if possible_results(revision, student, field) == {False}]
    sentences = []
    for field in stopped_by:
        if field == "branches":
            sentences.append(f"{student['branch']} is not included in the revised notice.")
        elif extra_rules.is_extra(field):
            named = "not_met" in new_value(revision, field)
            why = f"{who_decides(revision).capitalize()} confirmed that you do not meet this." if named else "By the college’s records, you do not meet this."
            # A student can have two placement notices open, so say which one this is about.
            sentences.append(f"The notice “{revision['title']}” says “{extra_rules.quote(revision, field)}”. {why}")
        elif field == "max_income":
            limit = show_value(field, new_value(revision, field))
            sentences.append(f"The family income limit is now {limit}, and yours is above it.")
        else:
            minimum = show_value(field, new_value(revision, field))
            sentences.append(f"The minimum CGPA is now {minimum}, and yours is {show_value(field, student['cgpa'])}.")
    if student["applied"]:
        sentences.append(f"{who_decides(revision).capitalize()} confirmed that this also applies to students who have already applied.")
    changes = [find_change(revision, field) for field in stopped_by]
    return _task(revision, student, changes[0], changes, "info", f"You are no longer eligible {_for(revision)}".strip(), sentences)
