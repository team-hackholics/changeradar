"""Check before publishing.

A draft is a normal revision that students cannot see. The office looks at its effect,
then publishes it. Publishing does not approve anything.
"""

import activity
import store
from tasks import show_ready_tasks


class CannotPublish(Exception):
    """Students cannot get this version. The message says what the office can do."""


class EarlierNotApproved(CannotPublish):
    """The version before this one still has changes that nobody approved."""


class NewerVersionExists(CannotPublish):
    """Another version already follows the same notice."""


def check_earlier(revision: dict) -> None:
    """Every change in the earlier version must be approved before this one can reach students."""
    if not (previous_id := revision["previous_revision_id"]):
        return
    if any(change["status"] != "approved" for change in store.load(previous_id)["changes"]):
        raise EarlierNotApproved("Please approve every change in the earlier version first.")


def check_no_newer(previous_id: str | None) -> None:
    """A notice can have only one published version after it. With two, a student could get tasks that disagree."""
    if not previous_id:
        return
    for revision in store.load_all():
        if revision["previous_revision_id"] == previous_id and revision["status"] == "published":
            name = revision["new_notice"]["file_name"]
            raise NewerVersionExists(
                f"A newer version of this notice is already published ({name}). Upload {name} again to open it, then add yours after it."
            )


def is_draft(revision: dict) -> bool:
    return revision["status"] == "draft"


def publish(revision_id: str) -> dict:
    """Raises KeyError if the revision does not exist. Publishing twice changes nothing."""
    with store.lock:
        revision = store.load(revision_id)
        if not is_draft(revision):
            return revision
        check_no_newer(revision["previous_revision_id"])
        check_earlier(revision)
        revision["status"] = "published"
        show_ready_tasks(revision)  # Only what did not change, such as a form deadline that is the same as before.
        activity.add(revision, activity.office(revision), "Published the notice")
        return store.save(revision)
