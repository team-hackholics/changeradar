"""The office's student list: reading the file, saving it, and what uploaded students then get."""

import copy
import json

import pytest
from fastapi.testclient import TestClient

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
    assert send(EXAMPLE).json() == {"added": 5, "updated": 0}
    assert send(EXAMPLE).json() == {"added": 0, "updated": 5}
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
