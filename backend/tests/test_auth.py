"""Each account can only see and do what belongs to it. These tests use the real login check."""

import time

import pytest
from fastapi.testclient import TestClient

import ai
import auth
import main
import store

client = TestClient(main.app)
PDFS = {number: (store.SAMPLES / f"notice_v{number}.pdf").read_bytes() for number in (1, 2)}
EVERYONE = ["office", "asha", "rohan", "meera", "kabir"]


@pytest.fixture(autouse=True)
def saved_readings(monkeypatch):
    monkeypatch.setattr(ai, "PROVIDERS", [])


def as_(account):
    """The header that this account's browser sends."""
    reply = client.post("/api/login", json={"account": account})
    assert reply.status_code == 200, reply.text
    return {"Authorization": f"Bearer {reply.json()['token']}"}


def get(path, account):
    return client.get(path, headers=as_(account))


def post(path, account, **data):
    return client.post(path, headers=as_(account), **data)


def two_notices():
    return {"old_file": ("v1.pdf", PDFS[1], "application/pdf"), "new_file": ("v2.pdf", PDFS[2], "application/pdf")}


def published():
    """The office uploads, answers and approves everything."""
    revision = post("/api/revisions", "office", files=two_notices()).json()
    path = f"/api/revisions/{revision['id']}"
    assert post(f"{path}/questions/q_min_cgpa", "office", json={"answer": "yes"}).status_code == 200
    assert post(f"{path}/questions/q_reporting_time", "office", json={"answer": "10:00"}).status_code == 200
    ids = [change["id"] for change in revision["changes"]]
    assert post(f"{path}/approve", "office", json={"change_ids": ids}).status_code == 200
    return revision["id"]


def calls():
    """Every call the backend has, with made-up ids in the address."""
    ids = {"revision_id": "rev1", "question_id": "q_min_cgpa", "student_id": "asha", "task_id": "rev1:asha:c_documents", "name": "exam_v1.pdf"}
    for path, methods in main.app.openapi()["paths"].items():
        for method in methods:
            yield method.upper(), path, path.format(**ids)


def test_nothing_works_without_login():
    seen = set()
    for method, path, address in calls():
        reply = client.request(method, address, json={"account": "asha"})
        seen.add((method, path))
        if (method, path) in auth.EVERYONE:
            assert reply.status_code == 200, address
        else:
            assert (reply.status_code, reply.json()["detail"]) == (401, "Please log in first."), address
    assert auth.EVERYONE | auth.OWN | auth.OWN_OR_OFFICE | auth.OWNER_OF_NOTICE | {auth.FINISH} <= seen


def test_a_student_can_only_use_their_own_calls():
    published()
    for method, path, address in calls():
        if (method, path) not in auth.EVERYONE:  # Every address is about Asha or the office's notice.
            assert client.request(method, address, headers=as_("rohan")).status_code == 403, address


def test_the_whole_demo_with_logins():
    revision_id = published()
    tasks = get("/api/students/asha/tasks", "asha").json()
    marksheet = next(task for task in tasks if task["kind"] == "action")
    done = f"/api/tasks/{marksheet['id']}/done"
    assert get("/api/students/asha/tasks", "office").json() == tasks  # The office can look,
    assert post(done, "office").status_code == 403  # but cannot finish it for Asha.
    assert post(done, "meera").status_code == 403
    assert post(done, "asha").status_code == 200
    assert get(f"/api/revisions/{revision_id}/progress", "office").status_code == 200
    assert post(f"/api/revisions/{revision_id}/reminders", "office").status_code == 200
    assert len(get("/api/students", "office").json()) == 4
    assert post("/api/sample", "office").status_code == 200


def test_a_students_own_notice_is_private():
    own = post("/api/students/asha/notices", "asha", files=two_notices()).json()
    path = f"/api/revisions/{own['id']}"
    for account in ("office", "rohan"):
        assert get(path, account).status_code == 403
        assert get("/api/students/asha/notices", account).status_code == 403
        assert post(f"{path}/approve", account, json={"change_ids": ["c_documents"]}).status_code == 403
        assert post(f"{path}/questions/q_reporting_time", account, json={"answer": "10:00"}).status_code == 403
    assert get(path, "asha").status_code == 200
    assert post(f"{path}/questions/q_reporting_time", "asha", json={"answer": "10:00"}).status_code == 200
    assert post(f"{path}/approve", "asha", json={"change_ids": ["c_documents", "c_deadline"]}).status_code == 200


def test_a_notice_that_does_not_exist():
    assert get("/api/revisions/rev99", "office").status_code == 404
    assert get("/api/revisions/rev99", "asha").status_code == 403


def test_the_accounts_show_no_marks():
    accounts = client.get("/api/accounts").json()
    assert [account["id"] for account in accounts] == EVERYONE
    assert all(set(account) == {"id", "name", "role"} for account in accounts)
    assert client.post("/api/login", json={"account": "nobody"}).status_code == 404


@pytest.mark.parametrize("token", ["", ".", "abc", "abc.def", "é.é", "WyJvZmZpY2UiLCA5OTk5OTk5OTk5XQ==."])
def test_a_made_up_token(token):
    assert auth.read_token(token) is None


def test_a_changed_or_old_token(monkeypatch):
    asha, office = auth.make_token("asha"), auth.make_token("office")
    assert auth.read_token(asha) == "asha"
    assert auth.read_token(office.split(".")[0] + "." + asha.split(".")[1]) is None
    later = time.time() + auth.VALID_FOR + 1
    monkeypatch.setattr(time, "time", lambda: later)
    assert auth.read_token(asha) is None


def test_the_secret(monkeypatch):
    first = auth._secret()
    monkeypatch.setenv("SUPABASE_SECRET_KEY", "made-up")
    from_key = auth._secret()
    monkeypatch.setenv("LOGIN_SECRET", "another")
    assert len({first, from_key, auth._secret()}) == 3
    assert b"made-up" not in from_key


def test_the_website_may_send_the_login():
    headers = {"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "authorization"}
    assert client.options("/api/students", headers=headers).status_code == 200
