"""Turns two sets of fields into a list of changes. No AI here, only plain rules."""

from reader import FIELDS

LISTS = {"documents", "branches"}
MISSING = {"value": None, "page": None, "quote": "", "vague": True}


def _same(field: str, old: dict, new: dict) -> bool:
    if old["vague"] or new["vague"]:
        # A vague line has no value to compare, so it only counts as the same
        # if the words did not change.
        return old["vague"] and new["vague"] and old["quote"] == new["quote"]
    if field in LISTS:
        return set(old["value"]) == set(new["value"])
    return old["value"] == new["value"]


def _side(found: dict) -> dict:
    return {key: found[key] for key in ("value", "page", "quote")}


def find_changes(old_fields: dict, new_fields: dict) -> list[dict]:
    """Return one change for every field that is different.

    If the new notice no longer mentions a field, we do not guess what that means.
    It becomes a vague change, so the office is asked.
    """
    changes = []
    for field in FIELDS:
        old, new = old_fields.get(field), new_fields.get(field)
        if old is None and new is None:
            continue
        old, new = old or MISSING, new or MISSING
        if _same(field, old, new):
            continue
        changes.append(
            {
                "id": f"c_{field}",
                "field": field,
                "vague": new["vague"],
                "resolved_value": None,
                # questions.py can still change this to needs_answer.
                "status": "needs_answer" if new["vague"] else "clear",
                "old": _side(old),
                "new": _side(new),
            }
        )
    return changes
