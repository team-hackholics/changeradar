"""Turns two sets of fields into a list of changes. No AI here, only plain rules."""

import extra_rules
from reader import FIELDS

LISTS = {"documents", "branches"}
TEXT = {"subject", "hall"}
MISSING = {"value": None, "page": None, "quote": "", "vague": True}


def _same(field: str, old: dict, new: dict) -> bool:
    if old["vague"] or new["vague"]:
        # There is no value to compare. Even if both notices use the same unclear words,
        # nobody knows what they mean, so the office is asked.
        return False
    if field in LISTS:
        return set(old["value"]) == set(new["value"])
    if field in TEXT:
        return old["value"].lower() == new["value"].lower()
    return old["value"] == new["value"]


def _all_fields(old_fields: dict, new_fields: dict, notice_type: str) -> list[str]:
    """Our fields, and then every other rule that one of the notices has."""
    extra = [name for name in dict.fromkeys([*new_fields, *old_fields]) if extra_rules.is_extra(name)]
    return FIELDS[notice_type] + [name for name in extra if not extra_rules.is_gone(old_fields.get(name), new_fields.get(name))]


def _side(found: dict) -> dict:
    return {key: found[key] for key in ("value", "page", "quote")}


def find_unchanged(old_fields: dict, new_fields: dict, notice_type: str = "placement") -> dict:
    """Return the value of every field that is the same in both notices.

    rules.py needs these. For example, the minimum CGPA still matters when only the
    deadline changed. A field that neither notice mentions sets no limit.
    """
    changed = {change["field"] for change in find_changes(old_fields, new_fields, notice_type)}
    values = {}
    for field in _all_fields(old_fields, new_fields, notice_type):
        if field not in changed:
            found = new_fields.get(field)
            values[field] = found["value"] if found else ([] if field == "documents" else None)
    return values


def find_changes(old_fields: dict, new_fields: dict, notice_type: str = "placement") -> list[dict]:
    """Return one change for every field that is different.

    If the new notice no longer mentions a field, we do not guess what that means.
    It becomes a vague change, so the office is asked. The same happens if the exam subject
    is different, because then these may be notices about two different exams.
    """
    changes = []
    for field in _all_fields(old_fields, new_fields, notice_type):
        old, new = old_fields.get(field), new_fields.get(field)
        if old is None and new is None:
            continue
        old, new = old or MISSING, new or MISSING
        if _same(field, old, new):
            continue
        vague = new["vague"] or field == "subject"
        changes.append(
            {
                "id": f"c_{field}",
                "field": field,
                "vague": vague,
                "resolved_value": None,
                # questions.py can still change this to needs_answer.
                "status": "needs_answer" if vague else "clear",
                "old": _side(old),
                "new": _side(new),
            }
        )
    return changes
