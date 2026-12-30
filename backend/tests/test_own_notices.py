"""A student uploads a notice for themselves, and confirms it in place of the office."""

import json

import pytest
from fastapi.testclient import TestClient

import ai
import main
import store

client = TestClient(main.app)
SAMPLE = json.loads((store.SAMPLES / "revision.json").read_text(encoding="utf-8"))
CLEAR = ["c_deadline", "c_documents", "c_branches"]


@pytest.fixture(autouse=True)
def made_up_ai(monkeypatch):
    def answer(prompt, **kwargs):
        side = "new" if "Report in the morning" in prompt.split("The notice:")[1] else "old"
        fields = {c["field"]: {**c[side], "vague": c[side]["value"] is None} for c in SAMPLE["changes"]}
        notice_date = SAMPLE[f"{side}_notice"]["notice_date"]
        return {"notice_type": "placement", "notice_date": notice_date, "title": SAMPLE["title"], "fields": fields}

    monkeypatch.setattr(ai, "ask_json", answer)


def files():
    names = {"old_file": "notice_v1.pdf", "new_file": "notice_v2.pdf"}
    return {key: (name, (store.SAMPLES / name).read_bytes(), "application/pdf") for key, name in names.items()}


def upload_own(student, code=200):
    reply = client.post(f"/api/students/{student}/notices", files=files())
    assert reply.status_code == code, reply.text
    return reply.json()


def approve(revision, *change_ids):
    reply = client.post(f"/api/revisions/{revision['id']}/approve", json={"change_ids": list(change_ids)})
    assert reply.status_code == 200, reply.text


def answer(revision, question_id, value):
    reply = client.post(f"/api/revisions/{revision['id']}/questions/{question_id}", json={"answer": value})
    assert reply.status_code == 200, reply.text
    return reply.json()


def tasks(student):
    return client.get(f"/api/students/{student}/tasks").json()


def test_only_the_student_who_uploaded_it_gets_anything():
    own = upload_own("asha")
    assert own["owner"] == "asha" and own["status"] == "published"
    assert [outcome["student_id"] for outcome in own["outcomes"]] == ["asha"]
    assert tasks("asha") == []  # Not confirmed yet.
    approve(own, *CLEAR)
    assert [task["title"] for task in tasks("asha")] == ["Upload your semester 5 marksheet"]
    assert tasks("meera") == tasks("rohan") == []


def test_nobody_is_asked_about_other_students():
    """The CGPA question is about Rohan, so Asha does not see it."""
    assert [question["id"] for question in upload_own("asha")["questions"]] == ["q_reporting_time"]
    assert [question["id"] for question in upload_own("rohan")["questions"]] == ["q_min_cgpa", "q_reporting_time"]


def test_the_texts_do_not_say_that_the_office_confirmed_it():
    own = upload_own("rohan")
    answer(own, "q_reporting_time", "10:00")
    saved = answer(own, "q_min_cgpa", "yes")
    texts = json.dumps([saved["outcomes"], saved["tasks"]])
    assert "you said this also applies" in texts and "You confirmed that this also applies" in texts
    assert "office" not in texts.replace("office_must_decide", "")
    saved = answer(own, "q_min_cgpa", "no")
    texts = json.dumps([saved["outcomes"], saved["tasks"]])
    assert "You said the new rule does not apply" in texts and "so you confirmed this one" in texts


def test_a_student_who_is_not_affected():
    own = upload_own("kabir")
    assert own["outcomes"][0]["outcome"] == "not_affected" and own["tasks"] == []


def test_each_student_and_the_office_have_their_own_copy():
    asha, meera = upload_own("asha"), upload_own("meera")
    approve(asha, *CLEAR)
    office = client.post("/api/revisions", files=files()).json()
    assert len({asha["id"], meera["id"], office["id"]}) == 3
    assert "owner" not in office and len(office["outcomes"]) == 4
    assert {change["status"] for change in office["changes"]} == {"clear", "needs_answer"}


def test_the_same_files_again_open_the_saved_notice():
    first = upload_own("asha")
    approve(first, *CLEAR)
    again = upload_own("asha")
    assert again["id"] == first["id"] and again["changes"][0]["status"] == "approved"


def test_a_notice_the_office_already_published_is_not_needed_twice():
    client.post("/api/revisions", files=files())
    assert "already published" in upload_own("asha", code=409)["detail"]


def test_a_draft_of_the_office_stays_secret():
    draft = client.post("/api/revisions", files=files(), data={"draft": "true"}).json()
    own = upload_own("asha")
    assert own["id"] != draft["id"] and own["status"] == "published"


def test_the_list_has_only_your_own_notices_newest_first():
    upload_own("meera")
    first = upload_own("asha")
    second = store.save({**first, "id": "rev10", "file_key": "other"})
    ids = [revision["id"] for revision in client.get("/api/students/asha/notices").json()]
    assert ids == [second["id"], first["id"]]
    assert client.get("/api/students/kabir/notices").json() == []


def test_the_office_cannot_continue_a_students_notice():
    own = upload_own("asha")
    reply = client.post("/api/revisions", files={"new_file": files()["new_file"]}, data={"previous_revision_id": own["id"]})
    assert reply.status_code == 400 and "A student uploaded" in reply.json()["detail"]


def test_an_unknown_student():
    upload_own("nobody", code=404)
    assert client.get("/api/students/nobody/notices").status_code == 404
    assert store.load_all() == []


def test_a_file_that_is_not_a_pdf():
    reply = client.post("/api/students/asha/notices", files={**files(), "new_file": ("a.pdf", b"hello", "application/pdf")})
    assert reply.status_code == 400 and "not a PDF" in reply.json()["detail"]


def test_progress_of_the_office_does_not_count_a_students_own_notice():
    own = upload_own("asha")
    approve(own, *CLEAR)
    office = client.post("/api/revisions", files=files()).json()
    states = {s["id"]: s["state"] for s in client.get(f"/api/revisions/{office['id']}/progress").json()["students"]}
    assert states["asha"] == "waiting"


def office_copy():
    return client.post("/api/revisions", files=files()).json()


def titles(student):
    return [task["title"] for task in tasks(student)]


def test_the_offices_answer_replaces_the_students_own():
    """Srushti's case: Rohan answers no, and the office answers yes."""
    own = upload_own("rohan")
    answer(own, "q_min_cgpa", "no")
    approve(own, *CLEAR, "c_min_cgpa")
    assert titles("rohan") == ["Upload your semester 5 marksheet"]
    office = office_copy()
    answer(office, "q_min_cgpa", "yes")
    approve(office, *CLEAR)
    assert titles("rohan") == ["Upload your semester 5 marksheet"]  # The office has not decided about Rohan yet.
    approve(office, "c_min_cgpa")
    assert titles("rohan") == ["You are no longer eligible"]
    assert client.get("/api/students/rohan/notices").json()[0]["replaced"] is True


def test_a_student_keeps_their_own_tasks_until_the_office_approves():
    own = upload_own("asha")
    approve(own, *CLEAR)
    office = office_copy()
    assert len(tasks("asha")) == 1 and tasks("asha")[0]["id"].startswith(own["id"])
    assert client.get("/api/students/asha/notices").json()[0]["replaced"] is False
    approve(office, *CLEAR)
    assert len(tasks("asha")) == 1 and tasks("asha")[0]["id"].startswith(office["id"])


def test_one_students_copy_does_not_replace_another():
    asha, meera = upload_own("asha"), upload_own("meera")
    approve(asha, *CLEAR)
    approve(meera, *CLEAR)
    assert len(tasks("asha")) == len(tasks("meera")) == 1


@pytest.mark.parametrize("first,second", [(["c_reporting_time"], CLEAR), (CLEAR, ["c_reporting_time"])])
def test_the_office_can_approve_in_any_order(first, second):
    """Srushti's case: a task never disappears before the office approved its own, and is never shown twice."""
    own = upload_own("asha")
    answer(own, "q_reporting_time", "10:00")
    approve(own, *CLEAR, "c_reporting_time")
    both = ["Report at 10:00 AM", "Upload your semester 5 marksheet"]
    assert sorted(titles("asha")) == both
    office = office_copy()
    answer(office, "q_reporting_time", "10:00")
    assert sorted(titles("asha")) == both
    approve(office, *first)
    assert sorted(titles("asha")) == both
    approve(office, *second)
    assert sorted(titles("asha")) == both
    assert all(task["id"].startswith(office["id"]) for task in tasks("asha"))
