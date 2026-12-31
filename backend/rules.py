"""Decides the outcome for each student, with the reason ("Why me?").

This is ordinary code. No AI is used here, and no student record leaves this file.
The rules are the Outcome table in DATA_FORMAT.md.
"""

from datetime import datetime
from itertools import product

import extra_rules
import store
from progress import published_versions

# upload.py only sends us these. Other types keep empty outcomes, because nothing is better than a wrong one.
NOTICE_TYPES = {"placement", "scholarship", "exam"}

# The fields that decide who may apply, for each type of notice. For an exam: who has it.
ELIGIBILITY = {
    "placement": ("branches", "min_cgpa"),
    "scholarship": ("branches", "min_cgpa", "max_income"),
    "exam": ("subject", "branches"),
}
RULE_NAMES = {"branches": "list of branches", "min_cgpa": "CGPA rule", "max_income": "income limit"}


def notice_type(revision: dict) -> str:
    return revision.get("notice_type", "placement")


def eligibility(revision: dict) -> tuple[str, ...]:
    return ELIGIBILITY[notice_type(revision)] + extra_rules.fields_in(revision)


def rule_name(revision: dict, field: str) -> str:
    return extra_rules.name(revision, field) if extra_rules.is_extra(field) else RULE_NAMES[field]


def add_outcomes(revision: dict, students: list[dict]) -> dict:
    """Fill in revision["outcomes"], one for each student, and return the revision."""
    students = remember_earlier(revision, students)
    revision["outcomes"] = [_decide(revision, student) for student in students]
    return revision


def remember_earlier(revision: dict, students: list[dict]) -> list[dict]:
    """When this follows an earlier version, note what happened there. Returns the students as they are now.

    1. Which applicants each rule had stopped, for example {"min_cgpa": {"rohan": "no_longer_eligible"}}.
       It is kept for each rule, so relaxing the CGPA rule lets Rohan back in, but a new deadline does not.
    2. What students have sent since, for example {"finished": {"asha": ["resume", "semester 5 marksheet"]}}.
       For an exam: which work is finished, for example {"finished": {"asha": ["c_deadline"]}} for the form.
    3. For an exam, the work that is still open in an earlier version, in the same shape as "finished".
    """
    if not revision.get("previous_revision_id"):
        return as_they_are_now(revision, students)
    previous = store.load(revision["previous_revision_id"])
    revision["earlier"] = {field: {} for field in eligibility(revision)} | {"finished": _finished(previous)}
    if notice_type(revision) == "exam":
        revision["earlier"]["open"] = _open(previous)
    students = as_they_are_now(revision, students)
    for field in eligibility(revision):
        for student in students:
            results = possible_results(previous, student, field)
            if student["applied"] and results != {True}:
                stopped = "no_longer_eligible" if results == {False} else "office_must_decide"
                revision["earlier"][field][student["id"]] = stopped
    return students


def _finished(previous: dict) -> dict[str, list[str]]:
    """Everyone who finished a task in the previous version or one before it, and the documents they sent.

    A task asks for everything that is still missing, so finishing it means all documents are in.
    An exam has no documents. There it is the end of the task's id: c_deadline is the form, and c_fee the fee.
    """
    finished = dict(previous.get("earlier", {}).get("finished", {}))
    for task in previous["tasks"]:
        if task["kind"] == "action" and task["status"] == "done":
            sent = [work_id(task)] if notice_type(previous) == "exam" else new_value(previous, "documents") or []
            finished[task["student_id"]] = list(dict.fromkeys(finished.get(task["student_id"], []) + sent))
    return finished


def _open(previous: dict) -> dict[str, list[str]]:
    """Who still has to fill the exam form or pay the fee, in the previous version or one before it."""
    found = {}
    for version in published_versions(previous):
        for task in version["tasks"]:
            if task["kind"] == "action" and task["status"] in ("todo", "waiting_approval"):
                found.setdefault(task["student_id"], []).append(work_id(task))
    return found


def work_id(task: dict) -> str:
    """The last part of rev1:asha:c_deadline."""
    return task["id"].split(":")[-1]


def has_finished(revision: dict, student: dict, work: str) -> bool:
    """In an earlier version of this exam notice. `work` is c_deadline for the form, or c_fee."""
    return work in revision.get("earlier", {}).get("finished", {}).get(student["id"], [])


def as_they_are_now(revision: dict, students: list[dict]) -> list[dict]:
    """The student records for this kind of notice, plus what students finished in earlier versions.

    Applying for the placement drive is not applying for a scholarship, so each has its own record.
    Nobody applies for an exam.
    """
    if notice_type(revision) == "exam":
        return [{**student, "applied": False, "submitted": []} for student in students]
    if notice_type(revision) == "scholarship":
        students = [{**student, **student["scholarship"]} for student in students]
    finished = revision.get("earlier", {}).get("finished", {})
    return [
        {**student, "applied": True, "submitted": student["submitted"] + finished[student["id"]]}
        if student["id"] in finished
        else student
        for student in students
    ]


def _earlier_results(revision: dict, student: dict, field: str) -> set[bool]:
    stopped = revision.get("earlier", {}).get(field, {}).get(student["id"])
    return {"no_longer_eligible": {False}, "office_must_decide": {True, False}}.get(stopped, {True})


def was_removed(revision: dict, student: dict, field: str) -> bool:
    """This rule already removed this applicant in an earlier version."""
    return _earlier_results(revision, student, field) == {False}


def _decide(revision: dict, student: dict) -> dict:
    if notice_type(revision) == "exam":
        return _decide_exam(revision, student)
    fields = eligibility(revision)
    could_apply = all(passes(student, field, old_value(revision, field)) for field in fields)
    news = _news(revision, student)

    # While a question is open, a rule can go either way. Work out the outcome for every
    # possible answer. If they are not all the same, this student has to wait for the office.
    answers = [possible_results(revision, student, field) for field in fields]
    if student["applied"]:
        could_apply = not any(was_removed(revision, student, field) for field in fields)
    outcomes = {_outcome(student, could_apply, all(passed), news) for passed in product(*answers)}
    outcome = outcomes.pop() if len(outcomes) == 1 else "office_must_decide"

    return {
        "student_id": student["id"],
        "outcome": outcome,
        "reason": _reason(revision, student, outcome, news),
    }


def _outcome(student: dict, could_apply: bool, can_apply: bool, news: list[str]) -> str:
    """The Outcome table, for a student whose result is certain."""
    if student["applied"]:
        if not can_apply:
            return "no_longer_eligible"
        if not could_apply:
            return "newly_eligible"  # Removed by an earlier version, and now back in.
        return "new_task" if news else "not_affected"
    if can_apply and could_apply:
        return "new_task" if news else "not_affected"
    if can_apply:
        return "newly_eligible"
    return "no_longer_eligible" if could_apply else "not_affected"


def possible_results(revision: dict, student: dict, field: str) -> set[bool]:
    """Can this student pass this rule? {True}, {False}, or both if the office must answer first."""
    change = find_change(revision, field)
    if change is None:
        # The rule is the same as before, so for someone who applied, so is the result.
        # Unless the office corrected their details, and now they do meet it.
        if student["applied"] and not passes(student, field, new_value(revision, field)):
            return _earlier_results(revision, student, field)
        return {passes(student, field, new_value(revision, field))}
    if is_unclear(change):
        # Someone who meets the rule that the AI suggests can apply, whatever the office answers.
        if extra_rules.is_extra(field) and extra_rules.meets(student, extra_rules.suggestion(change)):
            return {True}
        return {True, False}
    if extra_rules.is_extra(field) and not extra_rules.is_known(student, new_value(revision, field)):
        return {True, False}  # For example a student who was added later, without this detail.
    if passes(student, field, new_value(revision, field)):
        return {True}
    if not student["applied"]:
        return {False}
    # Already applied, but does not meet the new rule. Only the office can decide this.
    if was_removed(revision, student, field):
        return {False}
    # "no" means the new rule does not count for them, so the earlier result stays.
    answers = {"yes": {False}, "no": _earlier_results(revision, student, field)}
    return answers.get(_yes_no_answer(revision, field), {True, False})


def passes(student: dict, field: str, value) -> bool:
    if value is None:  # The notice sets no limit.
        return True
    if extra_rules.is_extra(field):
        return extra_rules.meets(student, value)
    if field == "subject":
        return value.lower() in [subject.lower() for subject in student["subjects"]]
    if field == "max_income":
        return student["family_income"] <= value
    return student["branch"] in value if field == "branches" else student["cgpa"] >= value


# Exams. A student has the exam if they take the subject and their branch is listed.


def _decide_exam(revision: dict, student: dict) -> dict:
    state = exam_state(revision, student)
    news = _exam_news(revision, student) if state == "has" else []
    if state == "unknown":
        outcome = "office_must_decide"
    elif state in ("joined", "left") or news:
        outcome = "new_task"  # For an exam this means something to know.
    else:
        outcome = "not_affected"
    return {"student_id": student["id"], "outcome": outcome, "reason": _exam_reason(revision, student, state, news)}


def exam_state(revision: dict, student: dict) -> str:
    """What happened to this student between the two notices.

    "has": in both. "joined" or "left": only in the new or the old one. "never": in neither.
    "unknown": the office must answer first.
    """
    same = same_exam(revision)
    if same is False:
        return "never"
    had = all(passes(student, field, value_before(revision, field)) for field in eligibility(revision))
    answers = [_exam_results(revision, student, field) for field in eligibility(revision)]
    has = {all(passed) for passed in product(*answers)}
    if has == {False} and not had:
        return "never"  # No answer can change this.
    if same is None or len(has) == 2:
        return "unknown"
    if has == {True}:
        return "has" if had else "joined"
    return "left"


def same_exam(revision: dict) -> bool | None:
    """Two subjects can mean two different exams. Only the office knows, so None means that we must ask."""
    change = find_change(revision, "subject")
    if change is None:
        return True
    old, new = change["old"]["value"], new_value(revision, "subject")
    if new is None:
        return None
    if old and old.lower() == new.lower():
        return True  # The new line was unclear, and the office said that the subject is the same.
    return {"yes": True, "no": False}.get(_yes_no_answer(revision, "subject"))


def value_before(revision: dict, field: str):
    """The old value. An old notice with an unclear subject was still about one subject, not about all of them."""
    value = old_value(revision, field)
    return new_value(revision, field) if value is None and field == "subject" else value


def _exam_results(revision: dict, student: dict, field: str) -> set[bool]:
    change = find_change(revision, field)
    # A subject is always marked as vague when it changed, but its value can still be known.
    unclear = change and (new_value(revision, field) is None if field == "subject" else is_unclear(change))
    return {True, False} if unclear else {passes(student, field, new_value(revision, field))}


def form_deadline(revision: dict) -> str | None:
    """The last date for the exam form and the fee. None if the notice has none, or if it is not clear yet."""
    change = find_change(revision, "deadline")
    return None if change and is_unclear(change) else new_value(revision, "deadline")


def exam_fee(revision: dict) -> int | None:
    change = find_change(revision, "fee")
    return None if change and is_unclear(change) else new_value(revision, "fee")


def _exam_news(revision: dict, student: dict) -> list[str]:
    """What changed for a student who has this exam, one sentence for each kind of news."""
    names = {"subject": "subject", "exam_time": "exam time", "hall": "hall", "reporting_time": "reporting time"}
    form_done = has_finished(revision, student, "c_deadline")
    if not form_done or (new_value(revision, "fee") and not has_finished(revision, student, "c_fee")):
        names["deadline"] = "form deadline"  # It does not matter to a student who has done both.
    names["fee"] = "exam fee"
    changed, confirmed, unclear = [], [], []
    for field, name in names.items():
        change = find_change(revision, field)
        if change is None:
            continue
        if field == "subject":
            if new_value(revision, field).lower() != (change["old"]["value"] or "").lower():
                changed.append(name)
        elif is_unclear(change):
            unclear.append(name)
        else:
            (confirmed if was_unclear(change) else changed).append(name)
    news = []
    for group, one, many in ((changed, "has", "have"), (confirmed, "was", "were"), (unclear, "is", "are")):
        end = {"has": "changed", "was": f"confirmed by {who_decides(revision)}", "is": "not clear yet"}[one]
        if group:
            news.append(f"the {join_words(group)} {one if len(group) == 1 else many} {end}")
    if not news and form_deadline(revision) and not form_done:
        news.append("the exam form is still to be filled")
    return news


def _exam_reason(revision: dict, student: dict, state: str, news: list[str]) -> str:
    subject = new_value(revision, "subject")
    takes = f"Takes {subject}" if subject else "Has this exam"

    if same_exam(revision) is False:
        who = who_decides(revision).capitalize()
        return f"{who} said that these notices are about two different exams, so nothing changes for this student."
    if state == "unknown":
        sentences = []
        if same_exam(revision) is None:
            sentences.append(
                f"{who_decides(revision).capitalize()} must first say if both notices are about the same exam."
                if subject
                else "The subject of this exam is not clear yet."
            )
        branches = find_change(revision, "branches")
        if branches and is_unclear(branches):
            sentences.append("The new list of branches is not clear yet.")
        return " ".join(sentences)
    if state == "joined":
        if not passes(student, "subject", value_before(revision, "subject")):
            return f"The exam is now about {subject}, which this student takes."
        return f"{takes}, and {student['branch']} is now included."
    if state == "has":
        if not news:
            return f"{takes}, and nothing changes for this student."
        return " ".join([f"{takes}, and {news[0]}."] + [f"{text[0].upper()}{text[1:]}." for text in news[1:]])

    problems = [text for field in eligibility(revision) if (text := _problem(revision, student, field))]
    if state == "left":
        return f"Had this exam, but {', and '.join(problems)}."
    return f"{problems[0][0].upper()}{problems[0][1:]}." if problems else "Did not have this exam before, and does not have it now."


# Reading the revision


def find_change(revision: dict, field: str) -> dict | None:
    return next((change for change in revision["changes"] if change["field"] == field), None)


def was_unclear(change: dict) -> bool:
    """The notice was vague. A value whose quote was not found is not trusted either."""
    return change["vague"] or change["new"]["value"] is None


def is_unclear(change: dict) -> bool:
    """The notice was vague, and the office has not answered yet."""
    return was_unclear(change) and change["resolved_value"] is None


def old_value(revision: dict, field: str):
    change = find_change(revision, field)
    if change and extra_rules.is_extra(field):
        return extra_rules.old_rule(change)
    return change["old"]["value"] if change else _unchanged_value(revision, field)


def new_value(revision: dict, field: str):
    """The office's answer if there is one, and what the notice said if not."""
    change = find_change(revision, field)
    if change is None:
        return _unchanged_value(revision, field)
    return change["new"]["value"] if change["resolved_value"] is None else change["resolved_value"]


def _unchanged_value(revision: dict, field: str):
    """A field that is the same in both notices is not in `changes`, but we still need its value."""
    try:
        return revision["unchanged"][field]
    except KeyError:
        if extra_rules.is_extra(field):
            return None  # This version did not have the rule yet.
        if notice_type(revision) == "exam" and field in ("deadline", "fee"):
            return None  # An exam notice from before we read these two.
        # Stop here. Guessing could give a student the wrong outcome.
        raise ValueError(f"{field} is not in the changes, and its value is missing from 'unchanged'.") from None


def _yes_no_answer(revision: dict, field: str) -> str | None:
    """Does the new rule also apply to students who have already applied?"""
    change = find_change(revision, field)
    for question in revision.get("questions", []):
        is_about_value = question["id"].endswith("_value")  # "Is this a rule?" is also yes or no.
        if question["change_id"] == change["id"] and question["answer_type"] == "yes_no" and not is_about_value:
            return question["answer"]
    return None


# Writing the reasons


def _news(revision: dict, student: dict) -> list[str]:
    """What is new for this student to do or know, apart from who may apply."""
    deadline = find_change(revision, "deadline")
    documents = find_change(revision, "documents")
    reporting = find_change(revision, "reporting_time")
    news = []
    # The new notice can leave these out. If the office then confirms what was there before, nothing is new.
    if deadline and not is_unclear(deadline) and new_value(revision, "deadline") == deadline["old"]["value"]:
        deadline = None
    if documents and not is_unclear(documents):
        if set(new_value(revision, "documents")) == set(documents["old"]["value"] or []):
            documents = None

    if documents and is_unclear(documents):
        news.append("the new list of documents is not clear yet")
    elif student["applied"] and (documents or deadline):
        missing = [item for item in new_value(revision, "documents") if item not in student["submitted"]]
        if missing:
            news.append(f"the {join_words(missing)} {'is' if len(missing) == 1 else 'are'} missing")
    elif documents:
        added = [item for item in new_value(revision, "documents") if item not in (documents["old"]["value"] or [])]
        verb = "is" if len(added) == 1 else "are"
        news.append(f"the {join_words(added)} {verb} now needed" if added else "fewer documents are needed")

    # The deadline does not matter to a student who has already sent everything.
    if deadline and (news or not student["applied"]):
        news.append(_deadline_news(deadline))

    if reporting and not news:
        news.append(f"the reporting time {'is not clear yet' if is_unclear(reporting) else 'has changed'}")
    return news


def _deadline_news(change: dict) -> str:
    if is_unclear(change):
        return "the new deadline is not clear yet"
    shift = deadline_shift(change)
    return f"the deadline is {shift}" if shift else "there is now a deadline"


def deadline_shift(change: dict) -> str | None:
    """For example "4 days earlier". None if the old notice had no deadline, or the office confirmed the same one."""
    if change["old"]["value"] in (None, change["resolved_value"]):
        return None
    old = datetime.fromisoformat(change["old"]["value"])
    new = datetime.fromisoformat(change["resolved_value"] or change["new"]["value"])
    days = abs((new.date() - old.date()).days)
    direction = "earlier" if new < old else "later"
    if days == 0:
        return f"{direction} on the same day"
    return f"{days} {'day' if days == 1 else 'days'} {direction}"


def _problem(revision: dict, student: dict, field: str) -> str | None:
    """Why this student does not meet the new rule, or None if they do or it is still unclear."""
    change = find_change(revision, field)
    value = new_value(revision, field)
    if field == "subject":  # Its change is always marked as vague, so look at this one first.
        return None if passes(student, field, value) else f"does not take {value}"
    if (change and is_unclear(change)) or passes(student, field, value):
        return None
    if extra_rules.is_extra(field):
        return f"the rule “{extra_rules.quote(revision, field)}” is not met"
    if field == "min_cgpa":
        return f"CGPA {float(student['cgpa'])} is below the {'new ' if change else ''}minimum of {float(value)}"
    if field == "max_income":  # Income is private, so do not repeat the student's own number.
        return f"family income is above the {'new ' if change else ''}limit of {show_rupees(value)} a year"
    if passes(student, field, old_value(revision, field)):
        return f"{student['branch']} is no longer included"
    return f"{student['branch']} is not included in either version"


def _reason(revision: dict, student: dict, outcome: str, news: list[str]) -> str:
    text = _reason_text(revision, student, outcome, news)
    return text[0].upper() + text[1:]


def _reason_text(revision: dict, student: dict, outcome: str, news: list[str]) -> str:
    # Only the rules that really stop this student, so not one the office said does not apply.
    stopped_by = [field for field in eligibility(revision) if possible_results(revision, student, field) == {False}]
    problems = [_problem(revision, student, field) for field in stopped_by]

    if outcome == "office_must_decide":
        return _waiting_reason(revision, student)

    if outcome == "no_longer_eligible":
        if student["applied"]:
            if all(was_removed(revision, student, field) for field in stopped_by):
                return f"{join_words(problems)}, and the office already decided this in an earlier version."
            return f"{join_words(problems)}, and {who_decides(revision)} said this also applies to students who have already applied."
        return f"Could apply before, but {join_words(problems)}."

    if outcome == "newly_eligible":
        parts = []
        now_included = passes(student, "branches", new_value(revision, "branches"))
        if now_included and not passes(student, "branches", old_value(revision, "branches")):
            parts.append(f"{student['branch']} is now included")
        if "max_income" in eligibility(revision):
            limit = new_value(revision, "max_income")
            if passes(student, "max_income", limit) and not passes(student, "max_income", old_value(revision, "max_income")):
                parts.append("there is no income limit now" if limit is None else f"family income is within the new limit of {show_rupees(limit)} a year")
        minimum = new_value(revision, "min_cgpa")
        if minimum is not None and passes(student, "min_cgpa", minimum):
            new = "new " if find_change(revision, "min_cgpa") else ""
            parts.append(f"CGPA {float(student['cgpa'])} meets the {new}minimum of {float(minimum)}")
        for field in filter(extra_rules.is_extra, eligibility(revision)):
            kept_out = was_removed(revision, student, field) or not passes(student, field, old_value(revision, field))
            if kept_out and passes(student, field, new_value(revision, field)):
                parts.append(f"the rule “{extra_rules.quote(revision, field)}” does not stop this student any more")
        return ", and ".join(parts) + "."

    if outcome == "new_task":
        reason = f"{'Already applied' if student['applied'] else 'Can still apply'}, but {join_words(news)}."
        if student["applied"] and any(find_change(revision, field) and _problem(revision, student, field) for field in eligibility(revision)):
            reason += f" {who_decides(revision).capitalize()} said the new rule does not apply to students who have already applied."
        return reason

    # not_affected
    if student["applied"]:
        return "Already applied, and nothing changes for this student."
    if problems:
        return f"{join_words(problems)}."
    return "Can still apply, and nothing changes for this student."


def _waiting_reason(revision: dict, student: dict) -> str:
    sentences = []
    for field in eligibility(revision):
        if len(possible_results(revision, student, field)) == 1:
            continue
        change = find_change(revision, field)
        if change is None or _yes_no_answer(revision, field) == "no":
            sentences.append(f"The question about the {rule_name(revision, field)} in the earlier version is still open.")
        elif extra_rules.is_extra(field) and is_unclear(change):
            sentences.append(f"{who_decides(revision).capitalize()} must first answer the question about “{extra_rules.quote(revision, field)}”.")
        elif extra_rules.is_extra(field) and not extra_rules.is_known(student, new_value(revision, field)):
            sentences.append(f"We have no record that shows if this student meets “{extra_rules.quote(revision, field)}”.")
        elif is_unclear(change):
            name = "minimum CGPA" if field == "min_cgpa" else RULE_NAMES[field]
            sentences.append(f"The new {name} is not clear yet.")
        elif field == "min_cgpa":
            minimum = float(new_value(revision, field))
            sentences.append(
                f"Already applied with CGPA {float(student['cgpa'])}, which is below the new minimum of {minimum}."
            )
        else:
            sentences.append(f"Already applied, but {_problem(revision, student, field)}.")
    return " ".join(sentences)


def who_decides(revision: dict) -> str:
    """A student who uploads a notice confirms it in place of the office."""
    return "you" if revision.get("owner") else "the office"


def show_rupees(amount: float) -> str:
    """The Indian way: 250000 becomes "₹2,50,000"."""
    digits = str(round(amount))
    start, last = digits[:-3], digits[-3:]
    while len(start) > 2:
        start, last = start[:-2], f"{start[-2:]},{last}"
    return f"₹{start},{last}" if start else f"₹{last}"


def join_words(parts: list[str]) -> str:
    """["a", "b", "c"] becomes "a, b and c", and an empty list becomes "none"."""
    if not parts:
        return "none"
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])} and {parts[-1]}"
