"""Check before publishing.

A draft is a normal revision that students cannot see. The office looks at its effect,
then publishes it. Publishing does not approve anything.
"""

import store


def is_draft(revision: dict) -> bool:
    return revision["status"] == "draft"


def publish(revision_id: str) -> dict:
    """Raises KeyError if the revision does not exist. Publishing twice changes nothing."""
    with store.lock:
        revision = store.load(revision_id)
        if not is_draft(revision):
            return revision
        revision["status"] = "published"
        return store.save(revision)
