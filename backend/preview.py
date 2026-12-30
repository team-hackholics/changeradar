"""Check before publishing.

A draft is a normal revision that students cannot see. The office looks at its effect,
then publishes it. Publishing does not approve anything.
"""

import activity
import store


class EarlierNotApproved(Exception):
    """The version before this one still has changes that nobody approved."""


def check_earlier(revision: dict) -> None:
    """Every change in the earlier version must be approved before this one can reach students."""
    if not (previous_id := revision["previous_revision_id"]):
        return
    if any(change["status"] != "approved" for change in store.load(previous_id)["changes"]):
        raise EarlierNotApproved("Please approve every change in the earlier version first.")


def is_draft(revision: dict) -> bool:
    return revision["status"] == "draft"


def publish(revision_id: str) -> dict:
    """Raises KeyError if the revision does not exist. Publishing twice changes nothing."""
    with store.lock:
        revision = store.load(revision_id)
        if not is_draft(revision):
            return revision
        check_earlier(revision)
        revision["status"] = "published"
        activity.add(revision, activity.office(revision), "Published the notice")
        return store.save(revision)
