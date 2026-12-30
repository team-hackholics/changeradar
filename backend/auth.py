"""Login. The demo accounts (the office, and each student in samples/students.json) open with one click,
because everyone who tries the demo may use them. A student the office uploaded needs a password. The login decides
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
import students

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
    password: str = ""  # Only the students that the office uploaded have one.


@router.get("/accounts")
def accounts() -> list[dict]:
    """The demo accounts, which anyone may open. The marks of the students stay in the backend."""
    demo = [{"id": student["id"], "name": student["name"], "role": "student"} for student in store.demo_students()]
    return [{"id": OFFICE, "name": "Placement office", "role": OFFICE}, *demo]


@router.post("/login")
def login(body: Login) -> dict:
    account = next((account for account in accounts() if account["id"] == body.account), None)
    if not account and body.password:
        account = _uploaded_account(body)
    if not account:
        raise HTTPException(404, "We could not find that account.")
    return {"token": make_token(account["id"]), "account": account}


def _uploaded_account(body: Login) -> dict:
    try:
        student = students.check_password(body.account, body.password)
    except students.TooManyTries:
        raise HTTPException(429, "Too many wrong tries. Please wait 15 minutes, or ask the office.") from None
    if not student:
        raise HTTPException(401, "The ID or the password is not right.")
    return {"id": student["id"], "name": student["name"], "role": "student"}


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
# For an uploaded student it also has a stamp of the password, so it ends with a new password or a removal.


def make_token(account_id: str) -> str:
    content = [account_id, int(time.time()) + VALID_FOR, students.stamp(account_id)]
    data = base64.urlsafe_b64encode(json.dumps(content).encode()).decode()
    return f"{data}.{_sign(data)}"


def read_token(token: str) -> str | None:
    """The account id, or None if the token is missing, changed, too old or from before a new password."""
    data, _, signature = token.partition(".")
    if not hmac.compare_digest(_sign(data).encode(), signature.encode()):
        return None
    account_id, until, *stamp = json.loads(base64.urlsafe_b64decode(data))  # Older tokens have no stamp.
    if time.time() >= until or (stamp[0] if stamp else "") != students.stamp(account_id):
        return None
    return account_id


def _sign(data: str) -> str:
    return hmac.new(_secret(), data.encode(), hashlib.sha256).hexdigest()


def _secret() -> bytes:
    """LOGIN_SECRET if it is set. If not, we make one from the Supabase key, so a restart logs nobody out."""
    if own := os.getenv("LOGIN_SECRET"):
        return own.encode()
    if key := os.getenv("SUPABASE_SECRET_KEY"):
        return hmac.new(key.encode(), b"changeradar login", hashlib.sha256).digest()
    return _random
