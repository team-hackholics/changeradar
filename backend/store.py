"""Loads and saves revisions.

For now each revision is one JSON file. In Phase 3 this changes to Supabase,
but `load` and `save` keep the same names, so no other file has to change.
"""

import json
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parent
SAMPLES = BACKEND.parent / "samples"
DATA = BACKEND / "data"


def _path(revision_id: str) -> Path:
    # The id comes from the web address, so allow only safe characters.
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", revision_id):
        raise KeyError(revision_id)
    return DATA / f"{revision_id}.json"


def load(revision_id: str) -> dict:
    """Return one revision. Raises KeyError if it does not exist."""
    path = _path(revision_id)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))

    # Nothing saved yet: fall back to the made-up sample.
    sample = json.loads((SAMPLES / "revision.json").read_text(encoding="utf-8"))
    if sample["id"] == revision_id:
        return sample
    raise KeyError(revision_id)


def save(revision: dict) -> dict:
    """Save the whole revision and return it."""
    path = _path(revision["id"])
    DATA.mkdir(exist_ok=True)
    # Write to a second file first, so a crash never leaves a half-written one.
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(revision, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)
    return revision


def load_students() -> list[dict]:
    """The made-up students used in the demo."""
    return json.loads((SAMPLES / "students.json").read_text(encoding="utf-8"))
