"""Task repair: when a newer version is approved, fix only the older tasks it changed.

No AI is used here. The rules are the table "Task repair" in DATA_FORMAT.md.
tasks.py writes the new tasks. This file decides what happens to the old ones:
keep them, replace them with a new one, or cancel them. A finished task is never touched.
"""

import store
from progress import published_versions
from rules import as_they_are_now, find_change, join_words, new_value

OPEN = ("todo", "waiting_approval")


def repair_tasks(revision: dict) -> list[dict]:
    """Repair the tasks of the versions before this one, when new tasks may have become visible.

    Returns the earlier versions that changed, so the caller can save them. An old task stays as
    it is until the new task that replaces it is visible, so a student never loses a task early.
    """
    if revision["status"] != "published":
        return []
    students = {student["id"]: student for student in as_they_are_now(revision, store.load_students())}
    changed = []
    for version in published_versions(revision)[1:]:  # The first one is this revision.
        old_tasks = [task for task in version["tasks"] if task["status"] in OPEN]
        if any([_repair(revision, students[task["student_id"]], task) for task in old_tasks]):
            changed.append(version)
    return changed


def summary(revision: dict, versions: list[dict]) -> str:
    """One line for the activity log, for example "Updated earlier tasks. Replaced: Meera."."""
    names = {student["id"]: student["name"] for student in store.load_students()}
    new_ids = {task["id"] for task in revision["tasks"]}
    replaced, cancelled = [], []
    for task in (task for version in versions for task in version["tasks"] if task["status"] == "cancelled"):
        if task["replaced_by"] in new_ids:
            replaced.append(names[task["student_id"]])
        elif task["replaced_by"] is None:
            cancelled.append(names[task["student_id"]])
    text = "Updated earlier tasks."
    if replaced:
        text += f" Replaced: {join_words(list(dict.fromkeys(replaced)))}."
    if cancelled:
        text += f" No longer needed: {join_words(list(dict.fromkeys(cancelled)))}."
    return text


def _repair(revision: dict, student: dict, old: dict) -> bool:
    """Cancel this old task if the new version made it out of date. True if it did."""
    visible = [
        task for task in revision["tasks"] if task["student_id"] == student["id"] and task["status"] in ("todo", "done")
    ]
    new = next((task for task in visible if _replaces(revision, task, old)), None)
    if new is None and not _not_needed(revision, student, old, visible):
        return False
    old["status"] = "cancelled"
    old["replaced_by"] = new["id"] if new else None
    return True


def _replaces(revision: dict, new: dict, old: dict) -> bool:
    """Is this new task the newer form of the old one?"""
    if _topic(old) == "eligibility":
        # "You are no longer eligible" goes as soon as any new task shows that they are back in.
        return _outcome(revision, new["student_id"]) == "newly_eligible"
    return _topic(new) == _topic(old)


def _not_needed(revision: dict, student: dict, old: dict, visible: list[dict]) -> bool:
    if any(_is_removal(revision, task) for task in visible):
        return True  # This student can no longer apply, so nothing from before counts.
    # The new list of documents can be shorter. Then someone who has sent everything is finished.
    documents = find_change(revision, "documents")
    if _topic(old) != "work" or not student["applied"] or not documents or documents["status"] != "approved":
        return False
    return set(student["submitted"]).issuperset(new_value(revision, "documents"))


def _topic(task: dict) -> str:
    """What a task is about. A student needs at most one open task about each."""
    if task["kind"] == "action":
        return "work"  # Apply, or upload what is missing.
    return "time" if task["id"].endswith(":c_reporting_time") else "eligibility"


def _is_removal(revision: dict, task: dict) -> bool:
    """This new task tells the student that they are no longer eligible."""
    return _topic(task) == "eligibility" and _outcome(revision, task["student_id"]) == "no_longer_eligible"


def _outcome(revision: dict, student_id: str) -> str:
    return next(item["outcome"] for item in revision["outcomes"] if item["student_id"] == student_id)
