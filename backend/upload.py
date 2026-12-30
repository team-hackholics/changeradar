"""Turns two uploaded PDFs into a saved revision."""

import hashlib
import importlib
from concurrent.futures import ThreadPoolExecutor
from threading import Lock

import compare
import reader
import store

# Srushti's steps, in the order they run. Each takes and returns the revision.
OFFICE_STEPS = [("questions", "add_questions"), ("rules", "add_outcomes"), ("tasks", "add_tasks")]

# One upload is saved at a time, so two uploads never get the same id.
_saving = Lock()


class BadNotice(Exception):
    """The office can fix this by uploading a different file."""


def file_key(old_data: bytes, new_data: bytes) -> str:
    """The same two files, in the same order, always give the same key."""
    return hashlib.sha256(hashlib.sha256(old_data).digest() + hashlib.sha256(new_data).digest()).hexdigest()


def _read(name: str, data: bytes) -> dict:
    try:
        found = reader.extract(reader.read_pdf(data))
    except reader.UnreadableNotice as error:
        raise BadNotice(f"The {name} notice: {error}") from error
    if not any(found["fields"].values()):
        raise BadNotice(f"The {name} notice: we found no deadline, documents, branches, CGPA or reporting time.")
    if not found["notice_date"]:
        raise BadNotice(f"The {name} notice: we could not find its date. Every notice needs a date on it.")
    return found


def run_office_steps(revision: dict) -> dict:
    """Add questions, outcomes and tasks. A step that is not written yet is skipped."""
    students = store.load_students()
    for module_name, function_name in OFFICE_STEPS:
        try:
            module = importlib.import_module(module_name)
        except ModuleNotFoundError as error:
            if error.name != module_name:
                raise
            continue
        revision = getattr(module, function_name)(revision, students)
    return revision


def make_revision(old_name: str, old_data: bytes, new_name: str, new_data: bytes) -> dict:
    key = file_key(old_data, new_data)
    if saved := store.find_by_file_key(key):
        return saved

    # Read both notices at the same time, because each one waits for the AI.
    with ThreadPoolExecutor(max_workers=2) as pool:
        old_job = pool.submit(_read, "old", old_data)
        new_job = pool.submit(_read, "new", new_data)
        old, new = old_job.result(), new_job.result()

    revision = {
        "id": "",
        "status": "published",
        "previous_revision_id": None,
        "file_key": key,
        "title": new["title"] or old["title"] or "Placement notice",
        "old_notice": {"file_name": old_name, "notice_date": old["notice_date"]},
        "new_notice": {"file_name": new_name, "notice_date": new["notice_date"]},
        "changes": compare.find_changes(old["fields"], new["fields"]),
        "unchanged": compare.find_unchanged(old["fields"], new["fields"]),
        "questions": [],
        "outcomes": [],
        "tasks": [],
    }
    with _saving:
        if saved := store.find_by_file_key(key):
            return saved
        revision["id"] = store.next_id()
        return store.save(run_office_steps(revision))
