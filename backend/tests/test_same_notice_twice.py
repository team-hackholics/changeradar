"""The same notice can arrive twice: from a student and the office, or as two newer versions. Uses our sample PDFs."""

import pytest
from fastapi.testclient import TestClient

import ai
import main
import store
import upload

client = TestClient(main.app)
V1, V2, V3 = ((store.SAMPLES / f"notice_v{number}.pdf").read_bytes() for number in (1, 2, 3))
OTHER_V3 = V3 + b"\n"  # Another file with the same text.
MARKSHEET, PHOTO = "Upload your semester 5 marksheet", "Upload your passport photo"


@pytest.fixture(autouse=True)
def saved_readings(monkeypatch):
    monkeypatch.setattr(ai, "PROVIDERS", [])


def pdf(name, data):
    return (name, data, "application/pdf")


def ok(reply, code=200):
    assert reply.status_code == code, reply.text
    return reply.json()


def office(old=V1, new=V2):
    return ok(client.post("/api/revisions", files={"old_file": pdf("old.pdf", old), "new_file": pdf("new.pdf", new)}))


def newer(previous, data=V3, name="v3.pdf", draft=False, code=200):
    form = {"previous_revision_id": previous["id"], "draft": str(draft).lower()}
    return ok(client.post("/api/revisions", files={"new_file": pdf(name, data)}, data=form), code)


def own(student, old, new, code=200):
    files = {"old_file": pdf("old.pdf", old), "new_file": pdf("new.pdf", new)}
    return ok(client.post(f"/api/students/{student}/notices", files=files), code)


def approve(revision, *fields):
    """Answer everything, then approve these fields, or all of them."""
    for question in ok(client.get(f"/api/revisions/{revision['id']}"))["questions"]:
        if question["answer"] is None:
            value = "yes" if question["answer_type"] == "yes_no" else "10:00"
            ok(client.post(f"/api/revisions/{revision['id']}/questions/{question['id']}", json={"answer": value}))
    ids = [change["id"] for change in revision["changes"] if not fields or change["field"] in fields]
    return ok(client.post(f"/api/revisions/{revision['id']}/approve", json={"change_ids": ids}))


def finish(student, title):
    task = next(task for task in shown(student) if task["title"] == title)
    ok(client.post(f"/api/tasks/{task['id']}/done"))


def shown(student):
    return ok(client.get(f"/api/students/{student}/tasks"))


def work(student):
    return [(task["title"], task["status"]) for task in shown(student) if task["kind"] == "action"]


# 1. A student finished the work in their own copy.


def test_finished_work_counts_for_the_office_too():
    approve(own("asha", V1, V2))
    finish("asha", MARKSHEET)
    revision = office()
    assert work("asha") == [(MARKSHEET, "done")]
    approve(revision)
    assert work("asha") == [(MARKSHEET, "done")]
    assert all(task["id"].startswith(revision["id"]) for task in shown("asha"))
    saved = store.load(revision["id"])
    assert [entry["who"] for entry in saved["log"] if entry["what"] == f"Had already finished: {MARKSHEET}"] == ["Asha"]
    assert work("meera") == [("Apply for the placement drive", "todo")]  # Nobody else is changed.
    # The next version asks only for what is new.
    approve(newer(revision))
    assert work("asha") == [(MARKSHEET, "done"), (PHOTO, "todo")]


def test_a_newer_draft_made_before_the_approval_knows_it_too():
    approve(own("asha", V1, V2))
    finish("asha", MARKSHEET)
    revision = office()
    draft = newer(revision, draft=True)
    approve(revision)
    tasks = [task["title"] for task in store.load(draft["id"])["tasks"] if task["student_id"] == "asha"]
    assert tasks == [PHOTO, "Report at 10:00 AM"]  # The draft was made before the office answered 10:00.


def test_work_that_is_not_finished_stays_to_do():
    approve(own("asha", V1, V2))
    approve(office())
    assert work("asha") == [(MARKSHEET, "todo")]


def test_the_office_needs_more_documents_than_the_student_confirmed():
    mine = approve(own("asha", V1, V2))
    finish("asha", MARKSHEET)
    mine = store.load(mine["id"])
    next(change for change in mine["changes"] if change["field"] == "documents")["new"]["value"] = ["resume"]
    store.save(mine)
    approve(office())
    assert work("asha") == [(MARKSHEET, "todo")]


def test_an_exam_notice_has_no_documents():
    """Found by Srushti: approving an exam that a student had uploaded too must not crash."""
    exam = {"notice_type": "exam", "fields": {}, "changes": [], "unchanged": {}, "tasks": []}
    assert upload._is_finished({"kind": "info", "title": "The exam is in Hall B"}, exam, exam) is False


# 2. The office added the notice as a newer version, and a student uploads the same two notices.


def test_a_student_cannot_repeat_a_newer_version():
    first = office()
    approve(first)
    approve(newer(first))
    assert "already published" in own("asha", V2, V3, code=409)["detail"]
    assert work("asha") == [("Upload your semester 5 marksheet and passport photo", "todo")]


def test_a_newer_version_replaces_what_the_student_made_before():
    first = office()
    approve(first)
    approve(own("meera", V2, V3))
    second = newer(first)
    approve(second)
    assert [task["title"] for task in shown("meera")].count("Apply for the placement drive") == 1
    assert ok(client.get("/api/students/meera/notices"))[0]["replaced"] is True


# 3. Two newer versions of the same notice.


def test_only_one_newer_version_can_be_published():
    first = office()
    approve(first)
    one, two = newer(first, draft=True), newer(first, OTHER_V3, "other.pdf", draft=True)
    ok(client.post(f"/api/revisions/{one['id']}/publish"))
    message = ok(client.post(f"/api/revisions/{two['id']}/publish"), 409)["detail"]
    assert "already published (v3.pdf)" in message
    assert store.load(two["id"])["status"] == "draft"
    ok(client.post(f"/api/revisions/{one['id']}/publish"))  # Again, which changes nothing.


@pytest.mark.parametrize("draft", [True, False])
def test_a_second_newer_version_is_refused_before_the_ai_is_asked(monkeypatch, draft):
    first = office()
    approve(first)
    published = newer(first)
    monkeypatch.setattr(ai, "ask_json", lambda *args, **kwargs: pytest.fail("The AI was asked"))
    newer(first, OTHER_V3, "other.pdf", draft, code=409)
    assert newer(first)["id"] == published["id"]  # The same file opens the one we have.


def test_two_uploads_at_the_same_moment(monkeypatch):
    first = office()
    approve(first)
    read = upload.read_notice

    def slow(name, data):
        monkeypatch.setattr(upload, "read_notice", read)
        newer(first)  # Someone else is faster.
        return read(name, data)

    monkeypatch.setattr(upload, "read_notice", slow)
    newer(first, OTHER_V3, "other.pdf", code=409)


def test_the_newest_version_can_get_a_next_one():
    first = office()
    approve(first)
    second = newer(first)
    approve(second)
    assert newer(second, OTHER_V3, "v4.pdf")["previous_revision_id"] == second["id"]
