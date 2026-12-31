"""Task repair: a third version fixes only the tasks it changed. One test for each row of the table in DATA_FORMAT.md."""

import copy
import json

import pytest
from fastapi.testclient import TestClient
from test_third_version import LATER, SAMPLE, next_version, second_version

import ai
import main
import reader
import store
import upload

client = TestClient(main.app)
PEOPLE = ["asha", "rohan", "meera", "kabir"]
ALL = [change["id"] for change in SAMPLE["changes"]]
PHOTO = ["resume", "semester 5 marksheet", "passport photo"]

# What the AI should read in samples/notice_v3.pdf.
THIRD = {
    "deadline": (LATER, "Submit everything by 12 January, 5:00 PM."),
    "documents": (PHOTO, "Applicants must submit a resume, semester 5 marksheet and passport photo."),
    "branches": (["Computer", "IT", "Electronics"], "Open to: Computer, IT, Electronics"),
    "min_cgpa": (7.5, "Minimum CGPA: 7.5"),
    "reporting_time": ("10:00", "Reporting time: 10:00 AM"),
}


def approve(revision_id, *change_ids, code=200):
    reply = client.post(f"/api/revisions/{revision_id}/approve", json={"change_ids": list(change_ids)})
    assert reply.status_code == code, reply.text
    return reply.json()


def answer(revision_id, question_id, value):
    reply = client.post(f"/api/revisions/{revision_id}/questions/{question_id}", json={"answer": value})
    assert reply.status_code == 200, reply.text
    return reply.json()


def finish(task_id, code=200):
    reply = client.post(f"/api/tasks/{task_id}/done")
    assert reply.status_code == code, reply.text
    return reply.json()


def sees(name):
    """The id and status of every task on this student's page."""
    return {task["id"]: task["status"] for task in client.get(f"/api/students/{name}/tasks").json()}


def saved(task_id):
    return next(task for task in store.load(task_id.split(":")[0])["tasks"] if task["id"] == task_id)


def outcome(revision_id, name):
    return next(item for item in store.load(revision_id)["outcomes"] if item["student_id"] == name)


@pytest.fixture
def second():
    """Version 2 is published and approved. Rohan is out, and the reporting time is 10:00."""
    second_version("yes")
    answer("rev1", "q_reporting_time", "10:00")
    approve("rev1", *ALL)
    return store.load("rev1")


# The table in DATA_FORMAT.md, one row at a time


def test_a_task_with_nothing_new_in_it_is_kept(second):
    before = {name: sees(name) for name in PEOPLE}
    next_version(second, 2, min_cgpa=7.6)  # Asha has 8.1 and Meera has 7.9.
    approve("rev2", "c_min_cgpa")
    assert {name: sees(name) for name in PEOPLE} == before


def test_a_changed_task_is_replaced(second):
    next_version(second, 2, deadline=LATER)
    approve("rev2", "c_deadline")
    old = saved("rev1:meera:c_branches")
    assert (old["status"], old["replaced_by"]) == ("cancelled", "rev2:meera:c_deadline")
    assert sees("meera") == {"rev1:meera:c_reporting_time": "todo", "rev2:meera:c_deadline": "todo"}
    assert saved("rev2:meera:c_deadline")["due"] == LATER


def test_a_new_reporting_time_replaces_only_the_old_time(second):
    next_version(second, 2, reporting_time="11:00")
    approve("rev2", "c_reporting_time")
    assert sees("asha") == {"rev1:asha:c_documents": "todo", "rev2:asha:c_reporting_time": "todo"}
    assert saved("rev1:asha:c_reporting_time")["replaced_by"] == "rev2:asha:c_reporting_time"


def test_a_document_that_is_not_needed_any_more(second):
    next_version(second, 2, documents=["resume"])
    approve("rev2", "c_documents")
    old = saved("rev1:asha:c_documents")
    assert (old["status"], old["replaced_by"]) == ("cancelled", None)  # Asha has already sent the resume.
    assert sees("asha") == {"rev1:asha:c_reporting_time": "todo"}


def test_a_shorter_list_counts_only_after_its_own_approval(second):
    next_version(second, 2, documents=["resume"], deadline=LATER)
    approve("rev2", "c_deadline")
    assert saved("rev1:asha:c_documents")["status"] == "todo"
    approve("rev2", "c_documents")
    assert saved("rev1:asha:c_documents")["status"] == "cancelled"


def test_a_student_who_is_out_keeps_no_old_tasks(second):
    next_version(second, 2, min_cgpa=8.3)
    answer("rev2", "q_min_cgpa", "yes")
    assert list(sees("asha")) == ["rev1:asha:c_documents", "rev1:asha:c_reporting_time"]
    approve("rev2", "c_min_cgpa")
    assert sees("asha") == {"rev2:asha:c_min_cgpa": "todo"}
    assert [task["replaced_by"] for task in store.load("rev1")["tasks"] if task["student_id"] == "asha"] == [None, None]
    assert sees("rohan") == {"rev1:rohan:c_min_cgpa": "todo"}  # Rohan was told before, and is not told twice.


def test_finished_work_that_is_still_enough(second):
    finish("rev1:asha:c_documents")
    done = saved("rev1:asha:c_documents")
    next_version(second, 2, deadline=LATER)
    approve("rev2", "c_deadline")
    assert saved("rev1:asha:c_documents") == done
    assert sees("asha") == {"rev1:asha:c_documents": "done", "rev1:asha:c_reporting_time": "todo"}
    assert outcome("rev2", "asha")["outcome"] == "not_affected"


def test_finished_work_when_something_more_is_needed(second):
    finish("rev1:asha:c_documents")
    done = saved("rev1:asha:c_documents")
    next_version(second, 2, documents=PHOTO)
    approve("rev2", "c_documents")
    assert saved("rev1:asha:c_documents") == done
    assert saved("rev2:asha:c_documents")["title"] == "Upload your passport photo"


def test_someone_who_applied_through_a_task_only_sends_the_rest(second):
    """Meera had not applied. After "Apply for the placement drive" is done, Meera has."""
    finish("rev1:meera:c_branches")
    next_version(second, 2, documents=PHOTO)
    approve("rev2", "c_documents")
    new = saved("rev2:meera:c_documents")
    assert (new["title"], new["detail"]) == (
        "Upload your passport photo",
        "You have already applied, but the placement drive now needs one more document.",
    )


def test_a_hidden_task_is_replaced_too(second):
    """This should not happen, because the earlier version must be approved first."""
    next(task for task in second["tasks"] if task["id"] == "rev1:meera:c_branches")["status"] = "waiting_approval"
    store.save(second)
    next_version(second, 2, deadline=LATER)
    approve("rev2", "c_deadline")
    assert saved("rev1:meera:c_branches")["replaced_by"] == "rev2:meera:c_deadline"


# When it happens


def test_nothing_happens_before_the_approval(second):
    before = {name: sees(name) for name in PEOPLE}
    draft = next_version(second, 2, documents=PHOTO, deadline=LATER)
    store.save({**draft, "status": "draft"})
    approve("rev2", "c_deadline", code=409)
    client.post("/api/revisions/rev2/publish")
    assert {name: sees(name) for name in PEOPLE} == before
    approve("rev2", "c_deadline")  # The new tasks need the documents as well.
    assert {name: sees(name) for name in PEOPLE} == before
    approve("rev2", "c_documents")
    assert sees("meera") == {"rev1:meera:c_reporting_time": "todo", "rev2:meera:c_documents": "todo"}


def test_work_finished_while_the_new_version_waits_is_not_asked_again(second):
    next_version(second, 2, documents=PHOTO)
    assert saved("rev2:asha:c_documents")["title"] == "Upload your semester 5 marksheet and passport photo"
    finish("rev1:asha:c_documents")
    assert saved("rev2:asha:c_documents")["title"] == "Upload your passport photo"
    approve("rev2", "c_documents")
    assert saved("rev1:asha:c_documents")["status"] == "done"


def test_finished_work_is_remembered_two_versions_later(second):
    finish("rev1:asha:c_documents")
    third = next_version(second, 2, reporting_time="11:00")
    approve("rev2", "c_reporting_time")
    next_version({**third, "questions": []}, 3, documents=PHOTO)
    approve("rev3", "c_documents")
    assert sees("asha") == {
        "rev1:asha:c_documents": "done", "rev2:asha:c_reporting_time": "todo", "rev3:asha:c_documents": "todo",
    }  # fmt: skip
    assert saved("rev3:asha:c_documents")["title"] == "Upload your passport photo"


def test_an_old_task_of_two_versions_ago_is_repaired(second):
    third = next_version(second, 2, reporting_time="11:00")
    approve("rev2", "c_reporting_time")
    next_version(third, 3, deadline=LATER)
    approve("rev3", "c_deadline")
    assert saved("rev1:asha:c_documents")["replaced_by"] == "rev3:asha:c_deadline"


def test_a_page_that_was_still_open_says_what_happened(second):
    next_version(second, 2, deadline=LATER)
    approve("rev2", "c_deadline")
    reply = finish("rev1:meera:c_branches", code=409)
    assert reply["detail"] == "A newer notice changed this task. Please refresh the page to see your tasks now."


def test_approving_again_changes_nothing(second):
    next_version(second, 2, deadline=LATER)
    approve("rev2", "c_deadline")
    before = store.load_all()
    approve("rev2", "c_deadline")
    assert store.load_all() == before


def test_the_log_says_who_got_a_new_task(second):
    next_version(second, 2, documents=["resume"])
    assert approve("rev2", "c_documents")["log"][-1]["what"] == (
        "Updated earlier tasks. Replaced: Meera. No longer needed: Asha."
    )


# Someone who comes back, or applies later


def test_back_in_replaces_the_bad_news(second):
    next_version(second, 2, min_cgpa=7.0)
    approve("rev2", "c_min_cgpa")
    assert sees("rohan") == {"rev2:rohan:c_min_cgpa": "todo"}
    assert saved("rev1:rohan:c_min_cgpa")["replaced_by"] == "rev2:rohan:c_min_cgpa"


def test_corrected_details_also_replace_the_bad_news(second, monkeypatch):
    """The office had Rohan's CGPA wrong. No rule changes, but with 7.6 he has work to do, not bad news."""
    corrected = [{**student, "cgpa": 7.6} if student["id"] == "rohan" else student for student in store.load_students()]
    monkeypatch.setattr(store, "load_students", lambda: corrected)
    next_version(second, 2, deadline=LATER)
    approve("rev2", "c_deadline")
    assert sees("rohan") == {"rev2:rohan:c_deadline": "todo"}
    assert saved("rev1:rohan:c_min_cgpa")["replaced_by"] == "rev2:rohan:c_deadline"


def test_nobody_is_told_that_they_are_out_and_when_to_report(second):
    next_version(second, 2, min_cgpa=7.0, reporting_time="11:00", deadline=LATER)
    approve("rev2", "c_min_cgpa", "c_reporting_time")  # Not the deadline, so there is nothing to upload yet.
    assert sees("rohan") == {"rev2:rohan:c_reporting_time": "todo"}


def test_an_answer_can_also_make_a_new_task_visible(second):
    """The CGPA is approved first. The new list of documents is clear only after the answer."""
    third = next_version(second, 2, min_cgpa=7.0, documents=None)
    next(change for change in third["changes"] if change["field"] == "documents")["vague"] = True
    store.save(upload.run_office_steps(third))
    approve("rev2", "c_min_cgpa")
    assert sees("rohan") == {"rev1:rohan:c_min_cgpa": "todo"}
    answer("rev2", "q_documents", "resume")
    assert sees("rohan") == {"rev2:rohan:c_min_cgpa": "todo"}
    assert saved("rev2:rohan:c_min_cgpa")["title"] == "You are eligible again"


def test_good_news_stays_when_something_else_changes(second):
    third = next_version(second, 2, min_cgpa=7.0, documents=["resume"])
    approve("rev2", "c_min_cgpa", "c_documents")
    assert saved("rev2:rohan:c_min_cgpa")["title"] == "You are eligible again"
    next_version(third, 3, reporting_time="11:00")
    approve("rev3", "c_reporting_time")
    assert sees("rohan") == {"rev2:rohan:c_min_cgpa": "todo", "rev3:rohan:c_reporting_time": "todo"}


def test_back_in_after_being_excused_from_the_cgpa_rule():
    """Rohan is out because of the branch, and the reason must not say that 7.2 meets 7.5."""
    second_version("no")
    answer("rev1", "q_reporting_time", "10:00")
    approve("rev1", *ALL)
    third = next_version(store.load("rev1"), 2, branches=["Computer"])
    answer("rev2", "q_branches", "yes")
    approve("rev2", "c_branches")
    next_version(third, 3, branches=["Computer", "IT"])
    assert outcome("rev3", "rohan") == {"student_id": "rohan", "outcome": "newly_eligible", "reason": "IT is now included."}
    approve("rev3", "c_branches")
    assert sees("rohan") == {"rev3:rohan:c_branches": "todo"}


def test_back_in_after_being_excused_from_the_branch_rule(second):
    """Rohan is out because of the CGPA. This crashed before, and the reason must not say that IT is included."""
    next_version(second, 2, branches=["Computer", "Electronics"])
    answer("rev2", "q_branches", "no")
    approve("rev2", "c_branches")
    next_version(store.load("rev2"), 3, min_cgpa=7.0)
    assert outcome("rev3", "rohan")["reason"] == "CGPA 7.2 meets the new minimum of 7.0."
    approve("rev3", "c_min_cgpa")
    assert sees("rohan") == {"rev3:rohan:c_min_cgpa": "todo"}


def test_someone_who_applies_after_the_approval_is_asked_about(second):
    """Meera fails both new rules. One is approved, and then Meera applies with the old task."""
    next_version(second, 2, min_cgpa=8.0, branches=["Computer", "IT"])
    approve("rev2", "c_min_cgpa")
    assert store.load("rev2")["questions"] == []
    finish("rev1:meera:c_branches")
    third = store.load("rev2")
    assert {question["id"] for question in third["questions"]} == {"q_branches", "q_min_cgpa"}
    assert {change["status"] for change in third["changes"]} == {"needs_answer"}
    assert outcome("rev2", "meera")["outcome"] == "office_must_decide"


# The real third notice


def test_the_third_sample_notice_has_every_line():
    notice = reader.read_pdf((store.SAMPLES / "notice_v3.pdf").read_bytes())
    text = " ".join(" ".join(notice.pages).split())
    assert all(quote in text for _, quote in THIRD.values()) and "Date: 7 January 2027" in text


def test_the_whole_demo_with_the_three_sample_notices(monkeypatch):
    def reading(prompt, **kwargs):
        text = prompt.split("The notice:")[1]
        if "passport photo" in text:
            fields = {name: {"value": value, "page": 1, "quote": quote, "vague": False} for name, (value, quote) in THIRD.items()}
            date = "2027-01-07"
        else:
            side = "new" if "Report in the morning" in text else "old"
            fields = {c["field"]: {**c[side], "vague": c[side]["value"] is None} for c in SAMPLE["changes"]}
            date = SAMPLE[f"{side}_notice"]["notice_date"]
        return copy.deepcopy({"notice_type": "placement", "notice_date": date, "title": SAMPLE["title"], "fields": fields})

    def send(data, **files):
        files = {key: (name, (store.SAMPLES / name).read_bytes(), "application/pdf") for key, name in files.items()}
        reply = client.post("/api/revisions", files=files, data=data)
        assert reply.status_code == 200, reply.text
        return reply.json()

    monkeypatch.setattr(ai, "ask_json", reading)
    send({}, old_file="notice_v1.pdf", new_file="notice_v2.pdf")
    answer("rev1", "q_min_cgpa", "yes")
    answer("rev1", "q_reporting_time", "10:00")
    approve("rev1", *ALL)
    finish("rev1:asha:c_documents")

    draft = send({"previous_revision_id": "rev1", "draft": "true"}, new_file="notice_v3.pdf")
    assert [change["field"] for change in draft["changes"]] == ["deadline", "documents"] and draft["questions"] == []
    assert {item["student_id"]: item["outcome"] for item in draft["outcomes"]} == {
        "asha": "new_task", "rohan": "no_longer_eligible", "meera": "new_task", "kabir": "not_affected",
    }  # fmt: skip
    client.post("/api/revisions/rev2/publish")
    approve("rev2", "c_deadline", "c_documents")
    assert {name: sees(name) for name in PEOPLE} == {
        "asha": {"rev1:asha:c_documents": "done", "rev1:asha:c_reporting_time": "todo", "rev2:asha:c_documents": "todo"},
        "rohan": {"rev1:rohan:c_min_cgpa": "todo"},
        "meera": {"rev1:meera:c_reporting_time": "todo", "rev2:meera:c_documents": "todo"},
        "kabir": {},
    }
    assert saved("rev2:asha:c_documents")["title"] == "Upload your passport photo"
    assert saved("rev2:asha:c_documents")["due"] == LATER
    progress = client.get("/api/revisions/rev2/progress").json()["students"]
    asha = next(student for student in progress if student["id"] == "asha")
    assert [(task["title"], task["status"]) for task in asha["tasks"]] == [
        ("Upload your passport photo", "todo"), ("Upload your semester 5 marksheet", "done"),
    ]  # fmt: skip
