"""Students that the office uploads from a list, next to the demo students in samples/students.json.

They are kept in one row of the same Supabase table as the notices (without Supabase, in data/students.json),
so there is nothing new to set up. Use made-up students only, because anyone can open the demo as the office.
"""

import copy
import csv
import hashlib
import hmac
import io
import json
import re
import secrets
import time
from datetime import datetime, timezone

import store
from reader import BRANCHES

MOST_STUDENTS = 200
MOST_BYTES = 200_000
NEEDED = ["id", "name", "branch", "cgpa", "applied", "family_income"]
ALPHABET = "abcdefghjkmnpqrstuvwxyz23456789"  # No 0 and o, or 1, l and i.
TRIES, WAIT = 5, 15 * 60  # After this many wrong passwords, wait this many seconds.

_wrong: dict[str, list[float]] = {}  # The times of the wrong tries, for each id.

_remote = None  # What Supabase holds, so that we do not ask it on every page.


class BadList(Exception):
    """The office can fix this in the file."""


class TooManyTries(Exception):
    """Someone may be guessing a password."""


# Saving


def _saved() -> dict:
    global _remote
    table = store._table()
    if table is None:
        path = store.DATA / "students.json"
        return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"students": []}
    if _remote is None:
        rows = table.select("data").eq("id", store.STUDENTS_ROW).execute().data
        _remote = rows[0]["data"] if rows else {"students": []}
    return copy.deepcopy(_remote)


def _save(data: dict) -> None:
    global _remote
    table = store._table()
    if table is None:
        store.DATA.mkdir(exist_ok=True)
        temporary = store.DATA / "students.tmp"
        temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        temporary.replace(store.DATA / "students.json")
        return
    now = datetime.now(timezone.utc).isoformat()
    table.upsert({"id": store.STUDENTS_ROW, "data": data, "updated_at": now}).execute()
    _remote = copy.deepcopy(data)


def added() -> list[dict]:
    """The uploaded students, in the same shape as the demo students."""
    return _saved()["students"]


# Reading the file


def _open_file(data: bytes, needed: list[str]) -> csv.DictReader:
    """A CSV file whose first line names at least these columns."""
    if len(data) > MOST_BYTES:
        raise BadList(f"This file is too big. Please upload at most {MOST_STUDENTS} students.")
    try:
        text = data.decode("utf-8-sig")  # Excel puts an invisible mark at the start.
    except UnicodeDecodeError:
        raise BadList("Please save the file as “CSV UTF-8” and upload it again.") from None
    reader = csv.DictReader(io.StringIO(text, newline=""))
    columns = [str(name).strip().lower() for name in reader.fieldnames or []]
    if missing := [name for name in needed if name not in columns]:
        raise BadList(f"The first line must name the columns. These are missing: {', '.join(missing)}.")
    reader.fieldnames = columns
    return reader


def read_ids(data: bytes) -> list[str]:
    """Only the "id" column of a CSV file. The other columns are not used and not saved."""
    try:
        ids = [(row["id"] or "").strip().lower() for row in _open_file(data, ["id"])]
    except csv.Error:
        raise BadList("We could not read this file. Please upload a CSV file.") from None
    if not (ids := list(dict.fromkeys(item for item in ids if item))):
        raise BadList("The file has no student ids.")
    return ids


def read_list(data: bytes) -> list[dict]:
    """The students in a CSV file. All of them or none: one bad line stops the whole file."""
    try:
        reader = _open_file(data, NEEDED)
        found, problems, seen = [], [], set()
        for row in reader:
            row = {name: (value or "").strip() for name, value in row.items() if name}
            if not any(row.values()):
                continue
            try:
                student = _student(row)
                if student["id"] in seen:
                    raise ValueError(f"the id “{student['id']}” is in the file twice.")
                seen.add(student["id"])
                found.append(student)
            except ValueError as problem:
                problems.append(f"Line {reader.line_num}: {problem}")
    except csv.Error:
        raise BadList("We could not read this file. Please upload a CSV file.") from None
    if problems:
        more = f" And {len(problems) - 5} more problems." if len(problems) > 5 else ""
        raise BadList(" ".join(problems[:5]) + more)
    if not found:
        raise BadList("The file has no students.")
    return found


def _student(row: dict) -> dict:
    student_id = row["id"].lower()
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,29}", student_id):
        raise ValueError("the id needs 2 to 30 letters, numbers or dashes.")
    if student_id == "office" or student_id in {student["id"] for student in store.demo_students()}:
        raise ValueError(f"the id “{student_id}” belongs to the demo.")
    name = " ".join(row["name"].split())
    if not 1 <= len(name) <= 60:
        raise ValueError("the name is missing or too long.")
    branch = BRANCHES.get(row["branch"].lower())
    if not branch:
        raise ValueError(f"we do not know the branch “{row['branch']}”. Please use: {', '.join(BRANCHES.values())}.")
    cgpa = _number(row["cgpa"])
    if cgpa is None or not 0 <= cgpa <= 10:
        raise ValueError("the CGPA must be a number from 0 to 10.")
    income = _number(row["family_income"].replace(",", ""))
    # "2.5" would mean lakh, so ask for the full amount.
    if income is None or not (income == 0 or 1000 <= income < 1e9):
        raise ValueError("the family income must be in rupees a year, for example 250000.")
    email = row.get("email", "")
    if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise ValueError(f"“{email}” is not an email address.")
    phone = re.sub(r"[ -]", "", row.get("phone", ""))
    if phone and not re.fullmatch(r"\+?\d{10,15}", phone):
        raise ValueError("the phone number needs 10 to 15 digits.")
    return {
        "id": student_id,
        "name": name,
        "branch": branch,
        "cgpa": cgpa,
        "applied": _yes(row["applied"], "applied"),
        "submitted": [item.lower() for item in _items(row.get("submitted", ""))],
        "family_income": round(income),
        "subjects": _items(row.get("subjects", "")),
        "scholarship": {
            "applied": _yes(row.get("scholarship_applied") or "no", "scholarship_applied"),
            "submitted": [item.lower() for item in _items(row.get("scholarship_submitted", ""))],
        },
        "email": email,
        "phone": phone,
    }


def _number(text: str) -> float | None:
    try:
        return float(text)
    except ValueError:
        return None


def _yes(text: str, column: str) -> bool:
    if text.lower() not in ("yes", "no"):
        raise ValueError(f"“{column}” must be yes or no.")
    return text.lower() == "yes"


def _items(text: str) -> list[str]:
    """A semicolon separates the items in one cell, for example "resume; marksheet"."""
    return list(dict.fromkeys(" ".join(item.split()) for item in text.split(";") if item.strip()))


# Changing the list


def add(records: list[dict]) -> dict:
    """Add these students. A student with the same id as an uploaded one is replaced, and keeps the password.

    "logins" has the passwords of the new students. Only this answer has them, because we save a fingerprint.
    """
    with store.lock:
        saved = _saved()
        current = {student["id"]: student for student in saved["students"]}
        new = [record for record in records if record["id"] not in current]
        if len(current) + len(new) > MOST_STUDENTS:
            raise BadList(f"The list can have at most {MOST_STUDENTS} students.")
        current.update({record["id"]: record for record in records})
        logins = saved.get("logins", {})
        passwords = []
        for record in new:
            password, logins[record["id"]] = _new_login()
            passwords.append({"id": record["id"], "name": record["name"], "password": password})
        _save({"students": list(current.values()), "logins": logins})
    return {"added": len(new), "updated": len(records) - len(new), "logins": passwords}


# Passwords


def new_password(student_id: str) -> dict:
    """For a student who lost theirs. Raises KeyError if they are not in the uploaded list."""
    with store.lock:
        saved = _saved()
        name = next((student["name"] for student in saved["students"] if student["id"] == student_id), None)
        if name is None:
            raise KeyError(student_id)
        password, saved.setdefault("logins", {})[student_id] = _new_login()
        _save(saved)
    _wrong.pop(student_id, None)
    return {"id": student_id, "name": name, "password": password}


def stamp(account_id: str) -> str:
    """Changes with every new password, so older logins stop working. Empty for the office and the demo students."""
    return _saved().get("logins", {}).get(account_id, {}).get("salt", "")


def check_password(student_id: str, password: str) -> dict | None:
    """The uploaded student with this id and password, or None."""
    student_id, password = student_id.strip().lower(), password.strip().lower()  # Phones like a capital first letter.
    now = time.monotonic()
    recent = [moment for moment in _wrong.get(student_id, []) if now - moment < WAIT]
    if len(recent) >= TRIES:
        raise TooManyTries
    saved = _saved()
    student = next((student for student in saved["students"] if student["id"] == student_id), None)
    login = saved.get("logins", {}).get(student_id)
    if student and login and hmac.compare_digest(_fingerprint(password, login["salt"]), login["hash"]):
        _wrong.pop(student_id, None)
        return student
    if len(_wrong) > 1000:  # Someone is trying many ids. Do not let the list grow for ever.
        _wrong.clear()
    _wrong[student_id] = [*recent, now]
    return None


def _new_login() -> tuple[str, dict]:
    password = "".join(secrets.choice(ALPHABET) for _ in range(10))
    salt = secrets.token_hex(16)
    return password, {"salt": salt, "hash": _fingerprint(password, salt)}


def _fingerprint(password: str, salt: str) -> str:
    """We can check a password with this, but nobody can read the password from it."""
    return hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=2**12, r=8, p=1).hex()


def listing() -> list[dict]:
    """For the office's page. Addresses and numbers are partly hidden, because the demo is open to everyone."""
    return [
        {
            "id": student["id"],
            "name": student["name"],
            "branch": student["branch"],
            "email": re.sub(r"^(.)[^@]*", r"\1•••", student["email"]),
            "phone": f"••••{student['phone'][-3:]}" if student["phone"] else "",
        }
        for student in added()
    ]


def remove_all() -> int:
    """Take out every uploaded student, with their results, tasks and reports. The demo students stay."""
    with store.lock:
        ids = {student["id"] for student in added()}
        if ids:
            for revision in store.load_all():
                if _forget(revision, ids):
                    store.save(revision)
        _save({"students": [], "logins": {}})
    return len(ids)


def _forget(revision: dict, ids: set[str]) -> bool:
    """True if this notice had something about these students."""
    changed = False
    if revision.get("owner") in ids and revision["status"] != "archived":
        revision["status"] = "archived"
        revision["file_key"] = f"{revision['id']}:{revision.get('file_key')}"  # So the same files can be used again.
        changed = True
    for key in ("outcomes", "tasks", "reports", "messages"):
        kept = [item for item in revision.get(key, []) if item["student_id"] not in ids]
        if len(kept) != len(revision.get(key, [])):
            revision[key] = kept
            changed = True
    for notes in revision.get("earlier", {}).values():
        for student_id in ids & notes.keys():
            del notes[student_id]
            changed = True
    return changed
