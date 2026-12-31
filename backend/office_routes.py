"""Srushti's calls: answer a question, approve changes, see tasks, mark as done, report a mistake.

The list of calls is in DATA_FORMAT.md. main.py loads `router`.
The decisions are in questions.py, rules.py, tasks.py and reports.py. This file only loads and saves.
Every change is made inside `with store.lock:`, so two clicks can't undo each other.
"""

from fastapi import APIRouter, HTTPException, UploadFile
from pydantic import BaseModel

import activity
import fees
import questions
import repair
import reports
import store
import students
import tasks
import upload

router = APIRouter(prefix="/api")


class Answer(BaseModel):
    answer: str | float


class Approval(BaseModel):
    change_ids: list[str]


class Report(BaseModel):
    revision_id: str
    kind: str  # details, notice or other
    text: str


class ReportAnswer(BaseModel):
    decision: str  # right or wrong
    reply: str = ""


@router.post("/revisions/{revision_id}/questions/{question_id}")
def answer_question(revision_id: str, question_id: str, body: Answer):
    with store.lock:
        revision = _load(revision_id)
        question = _find(revision["questions"], question_id, "question")
        try:
            questions.save_answer(revision, question, body.answer)
        except questions.BadAnswer as error:
            raise HTTPException(400, str(error))
        except questions.NotAllowed as error:
            raise HTTPException(409, str(error))
        activity.answered(revision, question)
        return _work_out_again(revision)


@router.post("/revisions/{revision_id}/approve")
def approve(revision_id: str, body: Approval):
    with store.lock:
        revision = _load(revision_id)
        if not body.change_ids:
            raise HTTPException(400, "Please choose at least one change.")
        for change_id in body.change_ids:
            _find(revision["changes"], change_id, "change")
        before = {change["id"] for change in revision["changes"] if change["status"] == "approved"}
        try:
            tasks.approve_changes(revision, body.change_ids)
        except questions.NotAllowed as error:
            raise HTTPException(409, str(error))
        activity.approved(revision, before)
        _save_and_repair(revision)
        _work_out_later(revision)
        return revision


@router.get("/students/{student_id}/tasks")
def student_tasks(student_id: str):
    """Only what this student may see: to do and done, from published notices."""
    _find(store.load_students(), student_id, "student")
    everything = store.load_all()
    return [
        task
        for revision in sorted(everything, key=lambda revision: int(revision["id"].removeprefix("rev")))
        if revision["status"] == "published"
        for task in upload.tasks_that_count(revision, everything)
        if task["student_id"] == student_id and task["status"] in ("todo", "done")
    ]


@router.post("/tasks/{task_id}/done")
def finish_task(task_id: str):
    with store.lock:
        revision_id = task_id.split(":")[0]  # rev1:asha:c_documents
        try:
            revision = store.load(revision_id)
        except KeyError:
            raise HTTPException(404, "We could not find that task.")
        task = _find(revision["tasks"], task_id, "task")
        # The page can still be open after the sample was started again, or after the office's copy replaced this one.
        if revision["status"] == "archived" or task not in upload.tasks_that_count(revision, store.load_all()):
            raise HTTPException(409, "This task does not count any more. Please refresh the page to see your tasks now.")
        try:
            tasks.mark_done(task)
        except questions.NotAllowed as error:
            raise HTTPException(409, str(error))
        activity.add(revision, activity.student(task["student_id"]), f"Finished: {task['title']}")
        store.save(revision)
        _work_out_later(revision)  # A newer version must not ask for this work again.
        return task


@router.post("/revisions/{revision_id}/paid")
def upload_paid_list(revision_id: str, file: UploadFile):
    """A CSV with the ids of the students who have paid. Only the office can use this, as auth.py lets nobody else."""
    try:
        ids = students.read_ids(file.file.read(students.MOST_BYTES + 1))
    except students.BadList as problem:
        raise HTTPException(400, str(problem))
    with store.lock:
        _load(revision_id)
        try:
            result, changed = fees.mark_paid(revision_id, ids)
        except questions.NotAllowed as error:
            raise HTTPException(409, str(error))
        for version in changed:
            _work_out_later(version)  # A newer version must not ask for the fee again.
        return result


@router.get("/students/{student_id}/reports")
def student_reports(student_id: str):
    """The results this student can report, and what they reported before."""
    _find(store.load_students(), student_id, "student")
    return {"results": reports.results(student_id), "reports": reports.of_student(student_id)}


@router.post("/students/{student_id}/reports")
def report_mistake(student_id: str, body: Report):
    _find(store.load_students(), student_id, "student")
    return _change_reports(body.revision_id, lambda revision: reports.add(revision, student_id, body.kind, body.text))


@router.get("/reports")
def waiting_reports():
    """What the office must still answer, about every notice."""
    return reports.waiting()


@router.post("/revisions/{revision_id}/reports/{student_id}")
def answer_report(revision_id: str, student_id: str, body: ReportAnswer):
    return _change_reports(revision_id, lambda revision: reports.answer(revision, student_id, body.decision, body.reply))


def _change_reports(revision_id: str, change) -> dict:
    with store.lock:
        revision = _load(revision_id)
        try:
            report = change(revision)
        except reports.BadReport as error:
            raise HTTPException(400, str(error))
        except questions.NotAllowed as error:
            raise HTTPException(409, str(error))
        store.save(revision)
        return report


def _load(revision_id: str) -> dict:
    try:
        revision = store.load(revision_id)
    except KeyError:
        raise HTTPException(404, "We could not find that notice.")
    if revision["status"] == "archived":
        raise HTTPException(409, "The sample was started again, so this is an old copy. Open the sample again on the Upload page.")
    return revision


def _find(items: list[dict], item_id: str, name: str) -> dict:
    for item in items:
        if item["id"] == item_id:
            return item
    raise HTTPException(404, f"We could not find that {name}.")


def _save_and_repair(revision: dict) -> dict:
    """Use this whenever a new task may have become visible, so an old one never stays beside it."""
    upload.count_own_work(revision)
    repaired = repair.repair_tasks(revision)
    if repaired:
        activity.add(revision, activity.APP, repair.summary(revision, repaired))
    # The new tasks first, so a crash in between can never leave a student with nothing.
    store.save(revision)
    for version in repaired:
        store.save(version)
    return revision


def _work_out_again(revision: dict) -> dict:
    """An answer can change the questions, outcomes and tasks, here and in every later version."""
    _save_and_repair(upload.run_office_steps(revision))
    _work_out_later(revision)
    return revision


def _work_out_later(revision: dict) -> None:
    for later in store.load_all():
        if later["previous_revision_id"] == revision["id"]:
            _work_out_again(later)


# The student list. Only the office can use these calls, as auth.py lets nobody else.


@router.get("/student-list")
def student_list():
    return {"demo": len(store.demo_students()), "students": students.listing()}


@router.post("/student-list")
def upload_student_list(file: UploadFile):
    try:
        return students.add(students.read_list(file.file.read(students.MOST_BYTES + 1)))
    except students.BadList as problem:
        raise HTTPException(400, str(problem))


@router.delete("/student-list")
def remove_student_list():
    return {"removed": students.remove_all()}


@router.post("/student-list/{student_id}/password")
def new_password(student_id: str):
    try:
        return students.new_password(student_id)
    except KeyError:
        raise HTTPException(404, "We could not find that student in the uploaded list.")
