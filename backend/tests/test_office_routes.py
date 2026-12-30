"""The whole demo, through the same calls the website uses."""

import itertools
import json

import pytest
from fastapi.testclient import TestClient

import ai
import main
import rules
import store
import upload

client = TestClient(main.app)
SAMPLE = json.loads((store.SAMPLES / "revision.json").read_text(encoding="utf-8"))
CLEAR = ["c_deadline", "c_documents", "c_branches"]
PEOPLE = ["asha", "rohan", "meera", "kabir"]


@pytest.fixture
def uploaded(monkeypatch):
    """Upload the two real sample PDFs. Only the AI's answer is made up."""

    def answer(prompt, **kwargs):
        side = "new" if "Report in the morning" in prompt.split("The notice:")[1] else "old"
        fields = {c["field"]: {**c[side], "vague": c[side]["value"] is None} for c in SAMPLE["changes"]}
        notice_date = SAMPLE[f"{side}_notice"]["notice_date"]
        return {"notice_type": "placement", "notice_date": notice_date, "title": SAMPLE["title"], "fields": fields}

    monkeypatch.setattr(ai, "ask_json", answer)
    files = {
        name: (path.name, path.read_bytes(), "application/pdf")
        for name, path in (("old_file", store.SAMPLES / "notice_v1.pdf"), ("new_file", store.SAMPLES / "notice_v2.pdf"))
    }
    reply = client.post("/api/revisions", files=files)
    assert reply.status_code == 200, reply.text
    return reply.json()


def approve(*change_ids, code=200):
    reply = client.post("/api/revisions/rev1/approve", json={"change_ids": list(change_ids)})
    assert reply.status_code == code, reply.text
    return reply.json()


def answer(question_id, value, code=200):
    reply = client.post(f"/api/revisions/rev1/questions/{question_id}", json={"answer": value})
    assert reply.status_code == code, reply.text
    return reply.json()


def titles():
    """What each student sees."""
    return {name: [t["title"] for t in client.get(f"/api/students/{name}/tasks").json()] for name in PEOPLE}


def outcome(revision, name):
    return next(o["outcome"] for o in revision["outcomes"] if o["student_id"] == name)


MARKSHEET, APPLY, REPORT = "Upload your semester 5 marksheet", "Apply for the placement drive", "Report at 10:00 AM"


def test_step_1_upload_is_the_same_as_the_sample(uploaded):
    assert {k: uploaded[k] for k in SAMPLE if k != "file_key"} == {k: v for k, v in SAMPLE.items() if k != "file_key"}
    assert titles() == {"asha": [], "rohan": [], "meera": [], "kabir": []}


def test_steps_2_to_4(uploaded):
    approve(*CLEAR)
    after_step_2 = {"asha": [MARKSHEET], "rohan": [], "meera": [APPLY], "kabir": []}
    assert titles() == after_step_2

    revision = answer("q_reporting_time", "10:00")
    assert next(c for c in revision["changes"] if c["id"] == "c_reporting_time")["status"] == "clear"
    assert titles() == after_step_2  # Answered, but not approved yet.

    approve("c_reporting_time")
    assert titles() == {"asha": [MARKSHEET, REPORT], "rohan": [], "meera": [APPLY, REPORT], "kabir": []}


def test_step_5a_yes(uploaded):
    approve(*CLEAR)
    assert outcome(answer("q_min_cgpa", "yes"), "rohan") == "no_longer_eligible"
    assert titles()["rohan"] == []
    approve("c_min_cgpa")
    (task,) = client.get("/api/students/rohan/tasks").json()
    assert task["kind"] == "info" and task["title"] == "You are no longer eligible"
    assert task["detail"] == (
        "The minimum CGPA is now 7.5, and yours is 7.2. "
        "The office confirmed that this also applies to students who have already applied."
    )


def test_step_5b_no(uploaded):
    approve(*CLEAR)
    answer("q_reporting_time", "10:00")
    approve("c_reporting_time")
    assert outcome(answer("q_min_cgpa", "no"), "rohan") == "new_task"
    assert titles()["rohan"] == []  # Between the answer and the approval, Rohan sees nothing.
    approve("c_min_cgpa")
    assert titles()["rohan"] == [MARKSHEET, REPORT]
    task = client.get("/api/students/rohan/tasks").json()[0]
    assert task["needs_changes"] == ["c_deadline", "c_documents", "c_min_cgpa"]


def test_step_6_mark_as_done(uploaded):
    revision = approve(*CLEAR)
    assert client.post("/api/tasks/rev1:asha:c_documents/done").json()["status"] == "done"
    status = {t["student_id"]: t["status"] for t in client.get("/api/revisions/rev1").json()["tasks"]}
    assert status == {"asha": "done", "meera": "todo"}
    assert titles()["asha"] == [MARKSHEET]  # Finished tasks stay on the student's list.
    assert client.post("/api/tasks/rev1:asha:c_documents/done").status_code == 409
    assert revision["tasks"][0]["status"] == "todo"


def test_a_finished_task_stays_done_after_later_answers(uploaded):
    approve(*CLEAR)
    client.post("/api/tasks/rev1:asha:c_documents/done")
    answer("q_min_cgpa", "no")
    answer("q_reporting_time", "10:00")
    revision = approve("c_min_cgpa", "c_reporting_time")
    assert next(t for t in revision["tasks"] if t["id"] == "rev1:asha:c_documents")["status"] == "done"
    assert len({t["id"] for t in revision["tasks"]}) == len(revision["tasks"])


def test_changing_the_answer_before_approval_leaves_no_old_task(uploaded):
    answer("q_min_cgpa", "no")
    revision = answer("q_min_cgpa", "yes")
    assert [t["id"] for t in revision["tasks"] if t["student_id"] == "rohan"] == ["rev1:rohan:c_min_cgpa"]


def test_approving_an_open_question_is_refused_and_approves_nothing(uploaded):
    assert approve("c_deadline", "c_min_cgpa", code=409) == {"detail": "Please answer the question first."}
    assert client.get("/api/revisions/rev1").json() == uploaded


def test_a_draft_cannot_be_approved_and_shows_nothing(uploaded):
    store.save({**uploaded, "status": "draft"})
    answer("q_reporting_time", "10:00")  # Answering is allowed.
    approve("c_deadline", code=409)
    assert not any(titles().values())


def test_a_student_who_was_on_hold_also_waits_for_that_change(uploaded):
    cgpa = next(c for c in uploaded["changes"] if c["id"] == "c_min_cgpa")
    cgpa["vague"], cgpa["new"]["value"] = True, None
    held = store.save(upload.run_office_steps(uploaded))
    assert outcome(held, "asha") == "office_must_decide"
    approve(*CLEAR)
    answer("q_min_cgpa_value", 7.5)
    answer("q_min_cgpa", "yes")
    assert titles()["asha"] == []  # Answered, but the office has not approved the CGPA change.
    approve("c_min_cgpa")
    assert titles()["asha"] == [MARKSHEET]


def test_hidden_tasks_cannot_be_marked_as_done(uploaded):
    assert client.post("/api/tasks/rev1:asha:c_documents/done").status_code == 409


def test_bad_requests_get_a_clear_message(uploaded):
    assert answer("q_reporting_time", "in the morning", code=400)["detail"] == "Please give a time, for example 10:00."
    answer("q_nothing", "yes", code=404)
    approve("c_nothing", code=404)
    approve(code=400)
    assert client.post("/api/revisions/rev9/approve", json={"change_ids": ["c_deadline"]}).status_code == 404
    assert client.get("/api/students/nobody/tasks").status_code == 404
    assert client.post("/api/tasks/rev1:nobody:c_x/done").status_code == 404
    assert client.post("/api/tasks/nothing/done").status_code == 404


def test_tasks_from_two_notices_are_both_shown(uploaded):
    second = {**uploaded, "id": "rev2", "file_key": "other", "tasks": []}
    store.save(upload.run_office_steps(second))
    approve(*CLEAR)
    client.post("/api/revisions/rev2/approve", json={"change_ids": CLEAR})
    ids = [t["id"] for t in client.get("/api/students/asha/tasks").json()]
    assert ids == ["rev1:asha:c_documents", "rev2:asha:c_documents"]


# Many different notices


def many_notices():
    """Every mix of changed, vague and unchanged fields, 3 x 3 x 3 x 4 x 3 of them."""
    base = {c["field"]: c for c in SAMPLE["changes"]}
    later = {**base["deadline"], "new": {**base["deadline"]["new"], "value": "2027-01-20T17:00:00+05:30"}}
    vague = {f: {**c, "vague": True, "new": {**c["new"], "value": None}} for f, c in base.items()}
    fewer = {**base["branches"], "new": {**base["branches"]["new"], "value": ["Electronics"]}}
    lower = {**base["min_cgpa"], "old": {**base["min_cgpa"]["old"], "value": 8.0}}
    options = {
        "deadline": [None, later, vague["deadline"]],
        "documents": [None, base["documents"], vague["documents"]],
        "branches": [None, base["branches"], fewer],
        "min_cgpa": [None, base["min_cgpa"], lower, vague["min_cgpa"]],
        "reporting_time": [None, base["reporting_time"], {**base["reporting_time"], "vague": False, "new": base["reporting_time"]["old"]}],
    }
    for combo in itertools.product(*options.values()):
        changes = [json.loads(json.dumps(c)) for c in combo if c]
        unchanged = {f: base[f]["old"]["value"] for f, c in zip(options, combo) if c is None}
        yield {**json.loads(json.dumps(SAMPLE)), "changes": changes, "unchanged": unchanged, "questions": [], "tasks": []}


GOOD = {
    "c_deadline": "2027-01-12T17:00",
    "c_documents": "resume, photo",
    "c_min_cgpa": 7.5,
    "c_reporting_time": "10:00",
}


@pytest.mark.parametrize("reply", ["yes", "no"])
def test_every_notice_ends_with_the_right_people_told(reply, monkeypatch):
    from questions import save_answer
    from tasks import approve_changes

    everyone = store.load_students() + json.loads((store.SAMPLES / "extra_students.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(store, "load_students", lambda: everyone)

    for revision in many_notices():
        for item in revision["changes"]:
            item["status"] = "clear"
        upload.run_office_steps(revision)
        while waiting := [q for q in revision["questions"] if q["answer"] is None]:
            # Approve what is clear while questions are open. Nobody on hold may be told anything.
            approve_changes(revision, [c["id"] for c in revision["changes"] if c["status"] == "clear"])
            held = {o["student_id"] for o in revision["outcomes"] if o["outcome"] == "office_must_decide"}
            assert not [t for t in revision["tasks"] if t["status"] != "waiting_approval" and t["student_id"] in held]
            seen = {t["id"]: dict(t) for t in revision["tasks"] if t["status"] == "todo"}
            asked = waiting[0]
            save_answer(revision, asked, reply if asked["answer_type"] == "yes_no" else GOOD[asked["change_id"]])
            upload.run_office_steps(revision)
            # What a student has already seen never changes.
            assert seen.items() <= {t["id"]: t for t in revision["tasks"]}.items()

        approve_changes(revision, [c["id"] for c in revision["changes"]])
        told = {t["student_id"] for t in revision["tasks"]}
        assert all(t["status"] == "todo" for t in revision["tasks"])
        for item in revision["outcomes"]:
            assert item["outcome"] != "office_must_decide"
            assert (item["student_id"] in told) == (item["outcome"] != "not_affected"), (item, revision["changes"])
        # Running the steps again changes nothing.
        before = json.dumps(revision)
        assert json.dumps(upload.run_office_steps(revision)) == before


# A page that was still open can show a task that does not count any more.
OLD_TASK = "This task does not count any more. Please refresh the page to see your tasks now."


def finish(task_id):
    reply = client.post(f"/api/tasks/{task_id}/done")
    return reply.status_code, reply.json().get("detail")


def test_a_task_from_before_the_sample_was_started_again(uploaded):
    approve(*CLEAR)
    assert client.post("/api/sample").status_code == 200
    before = store.load("rev1")
    assert before["status"] == "archived"
    assert finish("rev1:asha:c_documents") == (409, OLD_TASK)
    assert store.load("rev1") == before


def test_a_students_own_task_after_the_office_has_decided(uploaded):
    """The office's copy is still a draft, so Asha can upload the same notice and finish that task."""
    store.save({**store.load("rev1"), "status": "draft"})
    names = {"old_file": "notice_v1.pdf", "new_file": "notice_v2.pdf"}
    files = {key: (name, (store.SAMPLES / name).read_bytes(), "application/pdf") for key, name in names.items()}
    own = client.post("/api/students/asha/notices", files=files).json()["id"]
    assert client.post(f"/api/revisions/{own}/approve", json={"change_ids": CLEAR}).status_code == 200
    client.post("/api/revisions/rev1/publish")
    approve(*CLEAR)
    assert finish(f"{own}:asha:c_documents") == (409, OLD_TASK)
    assert finish("rev1:asha:c_documents")[0] == 200  # The office's own copy still works.
