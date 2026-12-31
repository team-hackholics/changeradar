"""The paid list: the office uploads the ids of the students who have paid the exam fee.

The app never takes money. Students pay on the college's own site, and only this list marks a fee as paid.
"""

import activity
import store
from progress import published_versions
from questions import NotAllowed
from tasks import mark_done


def mark_paid(revision_id: str, ids: list[str]) -> tuple[dict, list[dict]]:
    """Marks the open fee tasks of these students as done, also in an earlier version that is still open.

    Returns what happened, and the versions that changed. Those are saved. The same list again changes nothing.
    """
    versions = _all_versions(store.load(revision_id))
    revision = next((version for version in versions if version["id"] == revision_id), None)
    if not revision:
        raise NotAllowed("Please publish this notice first.")
    fees = [(version, task) for version in versions for task in version["tasks"] if task.get("confirmed_by") == "office"]
    if not fees:
        raise NotAllowed("No student has to pay a fee for this notice yet.")

    known = {student["id"] for student in store.load_students()}
    result = {"paid": [], "already": [], "no_fee": [], "unknown": [item for item in ids if item not in known]}
    changed = []
    for student_id in (item for item in ids if item in known):
        theirs = [(version, task) for version, task in fees if task["student_id"] == student_id]
        still_open = [(version, task) for version, task in theirs if task["status"] == "todo"]
        for version, task in still_open:
            mark_done(task, by_office=True)
            changed.append(version)
        has_paid = any(task["status"] == "done" for _, task in theirs)
        kind = "paid" if still_open else "already" if has_paid else "no_fee"
        result[kind].append(activity.student(student_id))

    if changed:
        activity.add(revision, "Office", f"Uploaded the paid list. Exam fee paid: {', '.join(result['paid'])}")
    changed = [version for version in versions if version in changed]
    for version in {item["id"]: item for item in [revision, *changed]}.values() if changed else []:
        store.save(version)
    return result, changed


def _all_versions(revision: dict) -> list[dict]:
    """The newest published version of this notice, and every one before it."""
    everything = store.load_all()
    newer = {item["previous_revision_id"]: item for item in everything if item["status"] == "published"}
    while revision["id"] in newer:
        revision = newer[revision["id"]]
    return published_versions(revision)
