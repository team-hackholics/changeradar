"""The office's student list: reading the file, saving it, and what uploaded students then get."""

import base64
import copy
import json

import pytest
from fastapi.testclient import TestClient

import auth
import main
import store
import students
import upload

client = TestClient(main.app)
SAMPLE = json.loads((store.SAMPLES / "revision.json").read_text(encoding="utf-8"))
EXAMPLE = (store.SAMPLES.parent / "frontend" / "public" / "students-example.csv").read_bytes()
HEADER = b"id,name,branch,cgpa,applied,family_income,email,phone\n"


def send(data: bytes):
    return client.post("/api/student-list", files={"file": ("list.csv", data, "text/csv")})


def notice():
    revision = {**copy.deepcopy(SAMPLE), "unchanged": {}}
    return store.save(upload.run_office_steps(revision))


def test_the_example_file_is_read_and_saved():
    first = send(EXAMPLE).json()
    assert (first["added"], first["updated"], len(first["logins"])) == (5, 0, 5)
    assert send(EXAMPLE).json() == {"added": 0, "updated": 5, "logins": []}
    assert [student["id"] for student in store.load_students()][:5] == ["asha", "rohan", "meera", "kabir", "cs101"]
    isha = students.added()[0]
    assert isha["submitted"] == ["resume"] and isha["subjects"] == ["Mathematics", "Operating Systems"]
    assert isha["scholarship"] == {"applied": True, "submitted": ["income certificate"]}


def test_the_page_never_gets_marks_or_whole_addresses():
    send(HEADER + b"x1,Lee,it,8,no,100000,lee@example.com,+91 90000 00123\n")
    listed = client.get("/api/student-list").json()
    assert listed == {
        "demo": 4,
        "students": [{"id": "x1", "name": "Lee", "branch": "IT", "email": "l•••@example.com", "phone": "••••123"}],
    }


@pytest.mark.parametrize(
    "line, problem",
    [
        (b"asha,A,IT,8,yes,100000,,", "belongs to the demo"),
        (b"office,A,IT,8,yes,100000,,", "belongs to the demo"),
        (b"a:b,A,IT,8,yes,100000,,", "letters, numbers or dashes"),
        (b"x1,,IT,8,yes,100000,,", "name is missing"),
        (b"x1,A,Civil Magic,8,yes,100000,,", "do not know the branch"),
        (b"x1,A,IT,11,yes,100000,,", "from 0 to 10"),
        (b"x1,A,IT,nan,yes,100000,,", "from 0 to 10"),
        (b"x1,A,IT,8,maybe,100000,,", "yes or no"),
        (b"x1,A,IT,8,yes,2.5,,", "rupees a year"),
        (b"x1,A,IT,8,yes,100000,not-an-address,", "not an email"),
        (b"x1,A,IT,8,yes,100000,,12345", "10 to 15 digits"),
        (b"x1,A,IT,8,yes,100000,,\nx1,B,IT,8,yes,100000,,", "twice"),
    ],
)
def test_one_bad_line_stops_the_whole_file(line, problem):
    reply = send(HEADER + b"good,Good,IT,8,yes,100000,,\n" + line + b"\n")
    assert reply.status_code == 400 and problem in reply.json()["detail"]
    assert students.added() == []


@pytest.mark.parametrize("data", [b"", b"name,branch\nA,IT\n", HEADER, b"\xff\xfe\x00", b"x" * 300_000])
def test_other_files_are_refused(data):
    assert send(data).status_code == 400


def test_no_more_than_200_students(monkeypatch):
    monkeypatch.setattr(students, "MOST_STUDENTS", 3)
    assert send(EXAMPLE).status_code == 400
    assert students.added() == []


def test_new_students_get_results_and_removing_them_takes_these_away():
    before = notice()
    assert len(before["outcomes"]) == 4
    send(EXAMPLE)
    revision = notice()
    assert len(revision["outcomes"]) == 9
    assert {task["student_id"] for task in revision["tasks"]} & {"cs101", "it102"}
    client.post("/api/revisions/rev1/approve", json={"change_ids": ["c_documents"]})
    assert client.get("/api/students/cs101/home").status_code == 200
    assert client.get("/api/revisions/rev1/progress").status_code == 200

    assert client.delete("/api/student-list").json() == {"removed": 5}
    saved = store.load("rev1")
    assert [item["student_id"] for item in saved["outcomes"]] == ["asha", "rohan", "meera", "kabir"]
    assert not {task["student_id"] for task in saved["tasks"]} - {"asha", "rohan", "meera", "kabir"}
    assert client.get("/api/students/cs101/home").status_code == 404
    assert client.get("/api/revisions/rev1/progress").status_code == 200


class FakeTable:
    """Just enough of the Supabase table."""

    def __init__(self):
        self.rows, self.filters = {}, []

    def select(self, columns):
        self.filters = []
        return self

    def eq(self, column, value):
        self.filters.append(lambda key: key == value)
        return self

    def neq(self, column, value):
        self.filters.append(lambda key: key != value)
        return self

    def upsert(self, row):
        self.filters = None
        self.rows[row["id"]] = row
        return self

    def execute(self):
        if self.filters is not None:
            found = [row for key, row in self.rows.items() if all(keep(key) for keep in self.filters)]
            return type("Answer", (), {"data": found})


def test_in_supabase_the_list_is_one_row_that_is_not_a_notice(monkeypatch):
    table = FakeTable()
    monkeypatch.setattr(store, "_table", lambda: table)
    monkeypatch.setattr(students, "_remote", None)
    send(EXAMPLE)
    assert list(table.rows) == ["students:list"]
    assert store.load_all() == [] and store.next_id() == "rev1"
    assert len(store.load_students()) == 9
    with pytest.raises(KeyError):
        store.load("students:list")
    monkeypatch.setattr(students, "_remote", None)  # As after a restart.
    assert len(students.added()) == 5


# Passwords. These tests use the real login check.


@pytest.fixture
def real_login(monkeypatch):
    monkeypatch.delitem(main.app.dependency_overrides, auth.check, raising=False)
    monkeypatch.setattr(students, "_wrong", {})


def log_in(account, password=""):
    return client.post("/api/login", json={"account": account, "password": password})


def as_who(account, password=""):
    return {"Authorization": f"Bearer {log_in(account, password).json()['token']}"}


def test_each_uploaded_student_gets_a_password_that_only_they_can_use(real_login):
    office = as_who("office")
    reply = client.post("/api/student-list", files={"file": ("l.csv", EXAMPLE, "text/csv")}, headers=office)
    passwords = {login["id"]: login["password"] for login in reply.json()["logins"]}
    assert len(set(passwords.values())) == 5 and all(len(password) == 10 for password in passwords.values())
    assert passwords["cs101"] not in (store.DATA / "students.json").read_text(encoding="utf-8")

    # One click only for the demo accounts, and the public list has no uploaded names.
    assert [account["id"] for account in client.get("/api/accounts").json()] == ["office", "asha", "rohan", "meera", "kabir"]
    assert log_in("cs101").status_code == 404
    assert log_in("cs101", passwords["it102"]).status_code == 401
    assert log_in("nobody", "x").status_code == 401
    isha = as_who(" CS101 ", passwords["cs101"].capitalize())
    assert client.get("/api/students/cs101/home", headers=isha).status_code == 200
    assert client.get("/api/students/it102/home", headers=isha).status_code == 403
    assert client.get("/api/student-list", headers=isha).status_code == 403
    assert client.post("/api/student-list/it102/password", headers=isha).status_code == 403


def test_uploading_again_keeps_the_password_and_a_new_one_replaces_it(real_login):
    first = students.add(students.read_list(EXAMPLE))["logins"][0]["password"]
    assert students.add(students.read_list(EXAMPLE))["logins"] == []
    assert log_in("cs101", first).status_code == 200
    second = client.post("/api/student-list/cs101/password", headers=as_who("office")).json()["password"]
    assert log_in("cs101", first).status_code == 401 and log_in("cs101", second).status_code == 200
    assert client.post("/api/student-list/asha/password", headers=as_who("office")).status_code == 404


def test_five_wrong_passwords_lock_the_account_for_a_while(real_login, monkeypatch):
    password = students.add(students.read_list(EXAMPLE))["logins"][0]["password"]
    assert [log_in("cs101", "wrong").status_code for _ in range(6)] == [401] * 5 + [429]
    assert log_in("cs101", password).status_code == 429
    later = students.time.monotonic() + students.WAIT + 1
    monkeypatch.setattr(students.time, "monotonic", lambda: later)
    assert log_in("cs101", password).status_code == 200


def test_a_removed_student_is_logged_out(real_login):
    password = students.add(students.read_list(EXAMPLE))["logins"][0]["password"]
    isha = as_who("cs101", password)
    students.remove_all()
    assert client.get("/api/students/cs101/home", headers=isha).status_code == 401
    assert log_in("cs101", password).status_code == 401


def test_a_new_password_or_a_new_list_ends_the_old_login(real_login):
    def opens(token):
        return client.get("/api/students/cs101/home", headers=token).status_code

    first = students.add(students.read_list(EXAMPLE))["logins"][0]["password"]
    before = as_who("cs101", first)
    students.add(students.read_list(EXAMPLE))  # The same list again keeps the password and the login.
    assert opens(before) == 200

    second = students.new_password("cs101")["password"]
    assert opens(before) == 401
    after = as_who("cs101", second)
    assert opens(after) == 200

    students.remove_all()
    students.add(students.read_list(EXAMPLE))  # The same id, maybe for another person.
    assert opens(after) == 401


def test_a_demo_login_made_before_stamps_still_works(real_login):
    content = json.dumps(["asha", 2**40]).encode()
    data = base64.urlsafe_b64encode(content).decode()
    token = {"Authorization": f"Bearer {data}.{auth._sign(data)}"}
    assert client.get("/api/students/asha/home", headers=token).status_code == 200
