"""Turns uploaded PDFs into a saved revision: two notices, or a newer version of one we have."""

import hashlib
import importlib
from concurrent.futures import ThreadPoolExecutor

import compare
import preview
import reader
import store

# Srushti's steps, in the order they run. Each takes and returns the revision.
OFFICE_STEPS = [("questions", "add_questions"), ("rules", "add_outcomes"), ("tasks", "add_tasks")]


class BadNotice(Exception):
    """The office can fix this by uploading a different file."""


def file_key(*parts: bytes) -> str:
    """The same files, in the same order, always give the same key."""
    return hashlib.sha256(b"".join(hashlib.sha256(part).digest() for part in parts)).hexdigest()


def _read(name: str, data: bytes) -> dict:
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
    return found


def _describe(name: str, found: dict) -> dict:
    notice = {"file_name": name, "notice_date": found["notice_date"]}
    if found["scanned"]:
        notice["scanned"] = True  # The pages remind the office to check it against the PDF.
    return notice


def run_office_steps(revision: dict) -> dict:
    """Add questions, outcomes and tasks. A step that is not written yet is skipped.

    A step must also list the notice types it knows, for example
    NOTICE_TYPES = {"placement", "scholarship"}. Without that list it only gets placement notices.
    No outcome is better than a wrong one.
    """
    students = store.load_students()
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


def _save_new(key: str, old: dict, new: dict, new_name: str, draft: bool, previous_id: str | None) -> dict:
    """`old` has the type, fields, title and notice of the version we compare with."""
    notice_type = new["notice_type"]
    if old["notice_type"] != notice_type:
        raise BadNotice(f"The old notice is about: {old['notice_type']}. The new one is about: {notice_type}. Please check the files.")
    revision = {
        "id": "",
        "status": "draft" if draft else "published",
        "previous_revision_id": previous_id,
        "file_key": key,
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
    with store.lock:
        # Someone may have uploaded the same files while we were reading.
        if saved := store.find_by_file_key(key):
            return saved
        revision["id"] = store.next_id()
        return store.save(run_office_steps(revision))


def make_revision(old_name: str, old_data: bytes, new_name: str, new_data: bytes, draft: bool = False) -> dict:
    """Compare two uploaded notices."""
    key = file_key(old_data, new_data)
    if saved := store.find_by_file_key(key):
        return saved

    # Read both notices at the same time, because each one waits for the AI.
    with ThreadPoolExecutor(max_workers=2) as pool:
        old_job = pool.submit(_read, "old", old_data)
        new_job = pool.submit(_read, "new", new_data)
        old, new = old_job.result(), new_job.result()

    old["notice"] = _describe(old_name, old)
    return _save_new(key, old, new, new_name, draft, None)


def make_next_revision(previous_id: str, new_name: str, new_data: bytes, draft: bool = False) -> dict:
    """Compare a newer version with a notice we already have. Raises KeyError if we do not have it."""
    previous = store.load(previous_id)
    if previous["status"] != "published":
        raise BadNotice("Publish the earlier version first, then upload the newer one.")
    if "fields" not in previous:
        raise BadNotice("We cannot add a newer version to the sample. Please upload both notices.")

    key = file_key(b"next", previous_id.encode(), new_data)
    if saved := store.find_by_file_key(key):
        return saved
    if not draft:
        preview.check_earlier({"previous_revision_id": previous_id})
    old = {
        "notice_type": previous.get("notice_type", "placement"),
        "fields": known_fields(previous),
        "title": previous["title"],
        "notice": previous["new_notice"],
    }
    return _save_new(key, old, _read("new", new_data), new_name, draft, previous_id)


def known_fields(revision: dict) -> dict:
    """What we know now: what the notice said, with the office's answers for its unclear lines."""
    fields = dict(revision["fields"])
    for change in revision["changes"]:
        if change["resolved_value"] is not None:
            fields[change["field"]] = {**change["new"], "value": change["resolved_value"], "vague": False}
    return fields
