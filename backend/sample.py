"""Starts our two sample notices again, so everyone can try the app from the beginning.

Nothing is deleted. The used copy is archived: students no longer see it, and it cannot be changed.
Only revisions made from our own sample files are archived, never another notice.
"""

import store
import upload

OLD, NEW = "notice_v1.pdf", "notice_v2.pdf"


def start() -> dict:
    """The sample as a draft that nobody has used yet."""
    old_data, new_data = ((store.SAMPLES / name).read_bytes() for name in (OLD, NEW))
    key = upload.file_key(old_data, new_data)
    old, new = upload.read_both(OLD, old_data, new_data)  # First, so nothing is archived if this fails.
    with store.lock:
        put_away(old_data, new_data, keep_unused=True)
        return upload.save_new(key, old, new, NEW, True, None)


def put_away(old_data: bytes, new_data: bytes, keep_unused: bool = False) -> None:
    """Archive what was made from these two sample files. Hold store.lock."""
    key = upload.file_key(old_data, new_data)
    for revision in _made_from_sample(key, old_data, new_data):
        if keep_unused and revision.get("file_key") == key and _is_unused(revision):
            continue
        revision["status"] = "archived"
        revision["file_key"] = f"{revision['id']}:{revision['file_key']}"  # So the same files can be uploaded again.
        store.save(revision)


def _is_unused(revision: dict) -> bool:
    return revision["status"] == "draft" and all(question["answer"] is None for question in revision["questions"])


def _made_from_sample(key: str, old_data: bytes, new_data: bytes) -> list[dict]:
    """The office's copy, each student's own copy, and every newer version of them."""
    keys = {key} | {upload.file_key(b"own", s["id"].encode(), old_data, new_data) for s in store.load_students()}
    everything = store.load_all()
    found = [revision for revision in everything if revision.get("file_key") in keys]
    for revision in found:  # The list grows while we go through it, so versions of versions are found too.
        found += [item for item in everything if item["previous_revision_id"] == revision["id"] and item not in found]
    return found
