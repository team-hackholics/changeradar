"""Login with made-up accounts: one for the office, and one for each student in samples/students.json.

There are no passwords, because everyone who tries the demo may use every account. The login decides
what each account can see and do. `check` runs before every call, and refuses what is not in the lists below,
so a new call is for the office only until someone adds it here.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

import store

OFFICE = "office"
VALID_FOR = 24 * 60 * 60  # Seconds. After that, one click logs in again.

EVERYONE = {
    ("GET", "/"),
    ("GET", "/api/health"),
    ("GET", "/api/accounts"),
    ("POST", "/api/login"),
    ("GET", "/notice-page"),  # The made-up college page, with made-up notices.
    ("GET", "/notice-page/{name}"),
}
# Only the student in the address.
OWN = {
    ("GET", "/api/students/{student_id}/home"),
    ("POST", "/api/students/{student_id}/ask"),
    ("GET", "/api/students/{student_id}/reports"),
    ("POST", "/api/students/{student_id}/reports"),
    ("GET", "/api/students/{student_id}/notices"),
    ("POST", "/api/students/{student_id}/notices"),
}
# The student in the address, or the office, which may look but not finish a task for someone.
OWN_OR_OFFICE = {("GET", "/api/students/{student_id}/tasks")}
FINISH = ("POST", "/api/tasks/{task_id}/done")
# A notice that a student uploaded is only for that student. Every other notice is only for the office.
OWNER_OF_NOTICE = {
    ("GET", "/api/revisions/{revision_id}"),
    ("POST", "/api/revisions/{revision_id}/questions/{question_id}"),
    ("POST", "/api/revisions/{revision_id}/approve"),
}

router = APIRouter(prefix="/api")
_random = secrets.token_bytes(32)


class Login(BaseModel):
    account: str


@router.get("/accounts")
def accounts() -> list[dict]:
    """Everyone who can log in. The marks of the students stay in the backend."""
    students = [{"id": student["id"], "name": student["name"], "role": "student"} for student in store.load_students()]
    return [{"id": OFFICE, "name": "Placement office", "role": OFFICE}, *students]


@router.post("/login")
def login(body: Login) -> dict:
    account = next((account for account in accounts() if account["id"] == body.account), None)
    if not account:
        raise HTTPException(404, "We could not find that account.")
    return {"token": make_token(account["id"]), "account": account}


def check(request: Request) -> None:
    """Runs before every call. main.py adds it to the whole app."""
    call = (request.method, request.scope["route"].path)
    if call in EVERYONE:
        return
    who = read_token(request.headers.get("Authorization", "").removeprefix("Bearer "))
    if not who:
        raise HTTPException(401, "Please log in first.")
    if call in OWN or call in OWN_OR_OFFICE:
        allowed = who == request.path_params["student_id"] or (who == OFFICE and call in OWN_OR_OFFICE)
    elif call == FINISH:
        allowed = [who] == request.path_params["task_id"].split(":")[1:2]  # rev1:asha:c_documents
    elif call in OWNER_OF_NOTICE:
        allowed = who == _owner(request.path_params["revision_id"])
    else:
        allowed = who == OFFICE
    if not allowed:
        raise HTTPException(403, "This account cannot do that. Please log in with the right account.")


def _owner(revision_id: str) -> str:
    try:
        return store.load(revision_id).get("owner") or OFFICE
    except KeyError:
        return OFFICE  # The call itself then says that the notice does not exist.


# The token says who is logged in and until when. Its signature proves that we made it.


def make_token(account_id: str) -> str:
    data = base64.urlsafe_b64encode(json.dumps([account_id, int(time.time()) + VALID_FOR]).encode()).decode()
    return f"{data}.{_sign(data)}"


def read_token(token: str) -> str | None:
    """The account id, or None if the token is missing, changed or too old."""
    data, _, signature = token.partition(".")
    if not hmac.compare_digest(_sign(data).encode(), signature.encode()):
        return None
    account_id, until = json.loads(base64.urlsafe_b64decode(data))
    return account_id if time.time() < until else None


def _sign(data: str) -> str:
    return hmac.new(_secret(), data.encode(), hashlib.sha256).hexdigest()


def _secret() -> bytes:
    """LOGIN_SECRET if it is set. If not, we make one from the Supabase key, so a restart logs nobody out."""
    if own := os.getenv("LOGIN_SECRET"):
        return own.encode()
    if key := os.getenv("SUPABASE_SECRET_KEY"):
        return hmac.new(key.encode(), b"changeradar login", hashlib.sha256).digest()
    return _random
