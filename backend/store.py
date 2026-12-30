"""Loads and saves revisions.

With Supabase settings, each revision is one row in the `revisions` table: its id, and
the whole revision as JSON. Without them, each revision is a file in backend/data.
"""

import json
import os
import re
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from threading import RLock

BACKEND = Path(__file__).resolve().parent
SAMPLES = BACKEND.parent / "samples"
DATA = BACKEND / "data"
TABLE = "revisions"
STUDENTS_ROW = "students:list"  # The uploaded students. The colon means no web address can ask for it as a notice.

# Hold this while you load a revision, change it and save it: `with store.lock:`.
# Otherwise two clicks at the same moment can undo each other.
lock = RLock()


@lru_cache(maxsize=1)
def _connect(url: str, key: str):
    from supabase import create_client

    return create_client(url, key)


def _table():
    """The Supabase table, or None when we are saving to files."""
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_SECRET_KEY")
    return _connect(url, key).table(TABLE) if url and key else None


def _check_id(revision_id: str) -> str:
    # The id comes from the web address, so allow only safe characters.
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", revision_id):
        raise KeyError(revision_id)
    return revision_id


def _all_files() -> list[dict]:
    return [json.loads(path.read_text(encoding="utf-8")) for path in DATA.glob("rev*.json")]


def load(revision_id: str) -> dict:
    """Return one revision. Raises KeyError if it does not exist."""
    _check_id(revision_id)
    table = _table()
    if table is not None:
        rows = table.select("data").eq("id", revision_id).execute().data
        if rows:
            return rows[0]["data"]
    elif (path := DATA / f"{revision_id}.json").exists():
        return json.loads(path.read_text(encoding="utf-8"))

    # Nothing saved yet: fall back to the made-up sample.
    sample = json.loads((SAMPLES / "revision.json").read_text(encoding="utf-8"))
    if sample["id"] == revision_id:
        return sample
    raise KeyError(revision_id)


def save(revision: dict) -> dict:
    """Save the whole revision and return it."""
    revision_id = _check_id(revision["id"])
    table = _table()
    if table is not None:
        now = datetime.now(timezone.utc).isoformat()
        table.upsert({"id": revision_id, "data": revision, "updated_at": now}).execute()
        return revision

    DATA.mkdir(exist_ok=True)
    path = DATA / f"{revision_id}.json"
    # Write to a second file first, so a crash never leaves a half-written one.
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(revision, indent=2, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)
    return revision


def find_by_file_key(file_key: str) -> dict | None:
    """The saved revision made from exactly the same two files, if there is one."""
    table = _table()
    if table is not None:
        rows = table.select("data").eq("data->>file_key", file_key).limit(1).execute().data
        return rows[0]["data"] if rows else None
    return next((revision for revision in _all_files() if revision.get("file_key") == file_key), None)


def load_all() -> list[dict]:
    """Every saved revision, drafts included."""
    table = _table()
    if table is not None:
        return [row["data"] for row in table.select("data").neq("id", STUDENTS_ROW).execute().data]
    return _all_files()


def next_id() -> str:
    """rev1, rev2 and so on."""
    table = _table()
    if table is not None:
        ids = [row["id"] for row in table.select("id").execute().data]
    else:
        ids = [revision["id"] for revision in _all_files()]
    numbers = [int(match[1]) for name in ids if (match := re.fullmatch(r"rev(\d+)", name))]
    return f"rev{max(numbers, default=0) + 1}"


def load_students() -> list[dict]:
    """The made-up students of the demo, and then the ones the office uploaded."""
    import students  # Here, because students.py uses this file too.

    return demo_students() + students.added()


def demo_students() -> list[dict]:
    """The made-up students used in the demo."""
    return json.loads((SAMPLES / "students.json").read_text(encoding="utf-8"))
