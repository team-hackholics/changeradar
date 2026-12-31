"""Turns uploaded PDFs into a saved revision: two notices, or a newer version of one we have."""

import hashlib
import importlib
from concurrent.futures import ThreadPoolExecutor

import activity
import compare
import extra_rules
import preview
import reader
import store
from rules import new_value

# Srushti's steps, in the order they run. Each takes and returns the revision.
OFFICE_STEPS = [("questions", "add_questions"), ("rules", "add_outcomes"), ("tasks", "add_tasks")]


class BadNotice(Exception):
    """This can be fixed by uploading a different file."""


class AlreadyPublished(Exception):
    """The office has already published the notice that a student is uploading."""


def file_key(*parts: bytes) -> str:
    """The same files, in the same order, always give the same key."""
    return _join(*(fingerprint(part) for part in parts))


def fingerprint(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _join(*fingerprints: str) -> str:
    return hashlib.sha256(b"".join(bytes.fromhex(item) for item in fingerprints)).hexdigest()


def read_notice(name: str, data: bytes) -> dict:
    try:
        found = reader.extract(reader.read_pdf(data))
    except reader.UnreadableNotice as error:
        raise BadNotice(f"The {name} notice: {error}") from error
    if not found["notice_type"]:
        raise BadNotice(f"The {name} notice: we could not tell if it is about a placement, a scholarship or an exam.")
    if not any(found["fields"].values()):
        raise BadNotice(f"The {name} notice: we found none of the details we look for, such as a deadline or a time.")
    if not found["notice_date"]:
        raise BadNotice(f"The {name} notice: we could not find its date. Every notice needs a date on it.")
    return {**found, "file": fingerprint(data)}


def _describe(name: str, found: dict) -> dict:
    notice = {"file_name": name, "notice_date": found["notice_date"]}
    if found["scanned"]:
        notice["scanned"] = True  # The pages remind the office to check it against the PDF.
    if found["provider"] == "backup":
        notice["saved_reading"] = True  # The pages say that the AI did not read it this time.
    return notice


def run_office_steps(revision: dict) -> dict:
    """Add questions, outcomes and tasks. A step that is not written yet is skipped.

    A step must also list the notice types it knows, for example
    NOTICE_TYPES = {"placement", "scholarship"}. Without that list it only gets placement notices.
    No outcome is better than a wrong one.
    """
    students = store.load_students()
    if owner := revision.get("owner"):
        # A student uploaded this one, so it is only about them.
        students = [student for student in students if student["id"] == owner]
    for module_name, function_name in OFFICE_STEPS:
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as error:
            if error.name != module_name:
                raise
            continue
        if revision.get("notice_type", "placement") not in getattr(module, "NOTICE_TYPES", {"placement"}):
            continue
        revision = getattr(module, function_name)(revision, students)
    return revision


def save_new(
    key: str,
    old: dict,
    new: dict,
    new_name: str,
    draft: bool,
    previous_id: str | None,
    owner: str | None = None,
    found_on_page: bool = False,
) -> dict:
    """`old` has the type, fields, title, notice and file of the version we compare with."""
    notice_type = new["notice_type"]
    if old["notice_type"] != notice_type:
        raise BadNotice(f"The old notice is about: {old['notice_type']}. The new one is about: {notice_type}. Please check the files.")
    new = {**new, "fields": extra_rules.keep_confirmed(old["fields"], new["fields"])}
    revision = {
        "id": "",
        "status": "draft" if draft else "published",
        "previous_revision_id": previous_id,
        "file_key": key,
        "new_file": new["file"],
        "notice_type": notice_type,
        "title": new["title"] or old["title"] or f"{notice_type.capitalize()} notice",
        "old_notice": old["notice"],
        "new_notice": _describe(new_name, new),
        "changes": compare.find_changes(old["fields"], new["fields"], notice_type),
        "unchanged": compare.find_unchanged(old["fields"], new["fields"], notice_type),
        "fields": new["fields"],
        "questions": [],
        "outcomes": [],
        "tasks": [],
    }
    if old.get("file"):  # Older revisions did not save it.
        revision["files"] = _join(old["file"], new["file"])
    if owner:
        revision["owner"] = owner
    if found_on_page:
        revision["found_on_page"] = True  # The agent started this one, not the office.
    with store.lock:
        # Someone may have uploaded the same files while we were reading.
        if saved := store.find_by_file_key(key):
            return saved
        preview.check_no_newer(previous_id)
        revision["id"] = store.next_id()
        revision = run_office_steps(revision)
        activity.uploaded(revision)
        return store.save(revision)


def make_revision(old_name: str, old_data: bytes, new_name: str, new_data: bytes, draft: bool = False) -> dict:
    """Compare two uploaded notices."""
    key = file_key(old_data, new_data)
    return store.find_by_file_key(key) or _compare_files(key, old_name, old_data, new_name, new_data, draft)


def make_own_revision(student_id: str, old_name: str, old_data: bytes, new_name: str, new_data: bytes) -> dict:
    """A student compares two notices for themselves, and confirms the changes in place of the office."""
    if _office_copy(file_key(old_data, new_data), store.load_all()):
        raise AlreadyPublished("The office has already published this notice. Your tasks from it are on the Student tasks page.")
    # The student is part of the key, so nobody gets the copy of the office or of another student.
    key = file_key(b"own", student_id.encode(), old_data, new_data)
    return store.find_by_file_key(key) or _compare_files(key, old_name, old_data, new_name, new_data, False, student_id)


def own_revisions(student_id: str) -> list[dict]:
    """The notices this student uploaded, newest first. `replaced` means that the office's result counts now."""
    everything = store.load_all()
    own = [
        {**revision, "replaced": office_has_decided(revision, everything)}
        for revision in everything
        if revision.get("owner") == student_id and revision["status"] != "archived"
    ]
    return sorted(own, key=lambda revision: int(revision["id"].removeprefix("rev")), reverse=True)


def _office_copy(files: str, everything: list[dict]) -> dict | None:
    """The office's published comparison of the same two files, also if the new one was added as a newer version."""
    for revision in everything:
        if revision["status"] == "published" and not revision.get("owner") and _files(revision) == files:
            return revision
    return None


def _files(revision: dict) -> str | None:
    return revision.get("files") or revision.get("file_key")  # Older revisions have only the file_key.


def count_own_work(revision: dict) -> bool:
    """Work that a student finished in their own copy also counts for the office. True if a task changed."""
    if revision["status"] != "published" or revision.get("owner"):
        return False
    changed = False
    for own in store.load_all():
        if not own.get("owner") or own["status"] != "published" or _files(own) != _files(revision):
            continue
        for task in revision["tasks"]:
            if task["student_id"] == own["owner"] and task["status"] == "todo" and _is_finished(task, revision, own):
                task["status"] = "done"
                activity.add(revision, activity.student(own["owner"]), f"Had already finished: {task['title']}")
                changed = True
    return changed


def _is_finished(task: dict, revision: dict, own: dict) -> bool:
    """The office may have confirmed more documents than the student did. Then there is still work to do."""
    if task["kind"] != "action" or task.get("confirmed_by"):  # Only news, or a payment that the office must see.
        return False
    is_exam = revision.get("notice_type") == "exam"  # An exam notice has no documents.
    if not is_exam and not set(new_value(revision, "documents") or []) <= set(new_value(own, "documents") or []):
        return False
    return any(
        done["kind"] == "action" and done["status"] == "done" and done["title"] == task["title"]
        for done in own["tasks"]
    )


def office_has_decided(own: dict, everything: list[dict]) -> bool:
    """Has everything from the office's copy reached this student? Then the student's own copy does not count.

    Until then the student keeps their own tasks, so nobody loses a deadline while the office is still busy.
    """
    if not (office := _office_copy(_files(own), everything)):
        return False
    theirs = [task for task in office["tasks"] if task["student_id"] == own["owner"]]
    if all(change["status"] == "approved" for change in office["changes"]):
        return True
    return bool(theirs) and all(task["status"] != "waiting_approval" for task in theirs)


def tasks_that_count(revision: dict, everything: list[dict]) -> list[dict]:
    """Leaves out what the office's copy has replaced in a student's own notice. Other notices keep every task."""
    if not revision.get("owner") or not (office := _office_copy(_files(revision), everything)):
        return revision["tasks"]
    if office_has_decided(revision, everything):
        return []
    # The office is not finished, so replace only the tasks it has already shown. The ids differ only in the notice.
    shown = {task["id"].split(":", 1)[1] for task in office["tasks"] if task["status"] in ("todo", "done")}
    return [task for task in revision["tasks"] if task["id"].split(":", 1)[1] not in shown]


def _compare_files(key, old_name, old_data, new_name, new_data, draft, owner=None) -> dict:
    old, new = read_both(old_name, old_data, new_data)
    return save_new(key, old, new, new_name, draft, None, owner)


def read_both(old_name: str, old_data: bytes, new_data: bytes) -> tuple[dict, dict]:
    # Read both notices at the same time, because each one waits for the AI.
    with ThreadPoolExecutor(max_workers=2) as pool:
        old_job = pool.submit(read_notice, "old", old_data)
        new_job = pool.submit(read_notice, "new", new_data)
        old, new = old_job.result(), new_job.result()

    old["notice"] = _describe(old_name, old)
    return old, new


def save_pair(old_name: str, old: dict, new_name: str, new: dict) -> dict:
    """Two notices that the agent found and read. Always a draft."""
    key = _join(old["file"], new["file"])
    return save_new(key, {**old, "notice": _describe(old_name, old)}, new, new_name, True, None, found_on_page=True)


def make_next_revision(
    previous_id: str, new_name: str, new_data: bytes, draft: bool = False, found_on_page: bool = False
) -> dict:
    """Compare a newer version with a notice we already have. Raises KeyError if we do not have it."""
    previous = store.load(previous_id)
    if previous.get("owner"):
        raise BadNotice("A student uploaded that notice for themselves. Please upload both notices.")
    if previous["status"] != "published":
        raise BadNotice("Publish the earlier version first, then upload the newer one.")
    if "fields" not in previous:
        raise BadNotice("We cannot add a newer version to the sample. Please upload both notices.")

    key = file_key(b"next", previous_id.encode(), new_data)
    if saved := store.find_by_file_key(key):
        return saved
    preview.check_no_newer(previous_id)  # Before the AI is asked.
    if not draft:
        preview.check_earlier({"previous_revision_id": previous_id})
    old = {
        "notice_type": previous.get("notice_type", "placement"),
        "fields": known_fields(previous),
        "title": previous["title"],
        "notice": previous["new_notice"],
        "file": previous.get("new_file"),
    }
    return save_new(key, old, read_notice("new", new_data), new_name, draft, previous_id, found_on_page=found_on_page)


def known_fields(revision: dict) -> dict:
    """What we know now: what the notice said, with the office's answers for its unclear lines."""
    fields = dict(revision["fields"])
    for change in revision["changes"]:
        if change["resolved_value"] is not None:
            fields[change["field"]] = {**change["new"], "value": change["resolved_value"], "vague": False}
    return fields
