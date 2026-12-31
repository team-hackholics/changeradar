"""A student asks a question. The AI only chooses what to look up, and never hears anything about the student."""

import json

import pytest
from fastapi.testclient import TestClient

import ai
import ask
import main
import store
from test_home import approve, finish, mine, setup, upload  # noqa: F401  (setup is used by every test)
from test_third_version import LATER, next_version

client = TestClient(main.app)


@pytest.fixture
def ai_says(monkeypatch):
    """Use it after the notices are read. It returns the prompts that the AI got."""
    prompts = []

    def choose(*lookups):
        def reply(prompt):
            prompts.append(prompt)
            return json.dumps({"lookups": list(lookups)})

        monkeypatch.setattr(ai, "PROVIDERS", [("gemini", reply)])
        return prompts

    return choose


def look(tool, notice="n1", field=None):
    return {"tool": tool, "notice": notice, "field": field}


def question(text, student="asha", status=200):
    reply = client.post(f"/api/students/{student}/ask", json={"question": text})
    assert reply.status_code == status, reply.text
    return reply.json()


def test_the_answer_comes_from_the_notice(ai_says):
    finish(upload())
    ai_says(look("result"), look("detail", field="deadline"))
    reply = question("Can I still apply?", "meera")
    assert reply["chosen_by"] == "ai"
    assert reply["lookups"][1] == {"tool": "detail", "field": "deadline", "notice": "Campus placement drive"}
    result, deadline = reply["blocks"]
    assert (result["outcome"], result["reason"]) == (
        "newly_eligible",
        "Electronics is now included, and CGPA 7.9 meets the new minimum of 7.5.",
    )
    assert (deadline["old"], deadline["new"]) == ("2027-01-14T17:00:00+05:30", "2027-01-10T17:00:00+05:30")
    assert deadline["quote"] == "Applicants must submit a resume and semester 5 marksheet by 10 January, 5:00 PM."
    assert deadline["time_left"] == "due in 23 hours"


def test_the_ai_hears_nothing_about_the_student(ai_says):
    finish(upload())
    prompts = ai_says(look("result"))
    for student in store.load_students():
        question("Am I affected?", student["id"])
    assert "JSON" in prompts[0]  # Groq refuses a prompt without this word.
    assert len(prompts) == 1  # The same question about the same notice looks the same for every student.
    for student in store.load_students():
        assert student["name"] not in prompts[0]
        assert str(student["cgpa"]) not in prompts[0]
        assert str(student["family_income"]) not in prompts[0]


def test_an_unclear_line_shows_what_the_office_confirmed(ai_says):
    finish(upload())
    ai_says(look("detail", field="reporting_time"))
    block = question("When must I report?")["blocks"][0]
    assert (block["new"], block["confirmed"], block["quote"]) == ("10:00", True, "Report in the morning")


def test_a_detail_that_did_not_change(ai_says):
    revision = upload("scholarship")
    finish(revision)
    assert all(change["field"] != "min_cgpa" for change in revision["changes"])
    ai_says(look("detail", field="min_cgpa"))
    block = question("Which CGPA do I need?")["blocks"][0]
    assert (block["changed"], block["new"], block["quote"]) == (False, 7.0, "Minimum CGPA: 7.0")


def test_nothing_before_the_office_has_approved(ai_says):
    revision = upload()
    prompts = ai_says(look("result"))
    assert question("Am I still in?", "rohan") == {"chosen_by": None, "lookups": [], "blocks": []}
    approve(revision, "c_deadline", "c_documents", "c_branches")
    assert question("Am I still in?", "rohan")["blocks"] == []
    assert question("Am I still in?", "asha")["blocks"] == []  # Asha has a task, but the notice is not decided.
    assert all("Campus placement drive" not in prompt for prompt in prompts)


def test_finishing_needs_the_students_click(ai_says):
    finish(upload())
    ai_says(look("finish"), look("tasks"))
    (block,) = question("I uploaded my marksheet")["blocks"]
    assert (block["title"], block["can_finish"]) == ("Upload your semester 5 marksheet", True)
    assert mine("asha")["tasks"][0]["status"] == "todo"
    assert client.post(f"/api/tasks/{block['id']}/done").status_code == 200
    assert question("I uploaded my marksheet")["blocks"] == [{"kind": "nothing", "notice": "Campus placement drive"}]


def test_a_task_from_an_earlier_version_is_still_found(ai_says):
    first = upload()
    finish(first)
    second = next_version(store.load(first["id"]), 2, reporting_time="11:00")
    approve(second)  # The marksheet did not change, so its task stays in the first version.
    ai_says(look("finish"))
    reply = question("I uploaded my marksheet")
    assert reply["lookups"][0]["notice"] == "Campus placement drive"
    assert [(block["kind"], block.get("id")) for block in reply["blocks"]] == [("task", "rev1:asha:c_documents")]


def test_a_newer_version_that_is_only_partly_approved(ai_says):
    first = upload()
    finish(first)
    second = next_version(store.load(first["id"]), 2, deadline=LATER, reporting_time="11:00")
    approve(second, "c_deadline")  # The student still sees the first version, but already has the newer task.
    open_tasks = [task["id"] for task in mine("asha")["tasks"] if task["kind"] == "action" and task["status"] == "todo"]
    assert open_tasks and all(task.startswith("rev2:") for task in open_tasks)
    ai_says(look("tasks"))
    assert [block.get("id") for block in question("What do I have to do?")["blocks"]] == open_tasks


def test_tasks_of_another_notice_are_left_out(ai_says):
    finish(upload())
    finish(upload("scholarship"))
    ai_says(look("tasks", "n1"))  # The newest one, so the scholarship.
    assert {block["notice"] for block in question("What must I do for the scholarship?")["blocks"]} == {"Merit scholarship 2027"}


@pytest.mark.parametrize(
    "wrong",
    [
        {"tool": "delete", "notice": "n1", "field": None},
        {"tool": "result", "notice": "rev1", "field": None},
        {"tool": "result", "notice": None, "field": None},
        {"tool": "detail", "notice": "n1", "field": "family_income"},
        {"tool": "detail", "notice": "n1", "field": "hall"},  # Not in a placement notice.
        {"tool": ["result"], "notice": "n1"},
        "result",
        None,
    ],
)
def test_a_wrong_choice_is_ignored(ai_says, wrong):
    finish(upload())
    ai_says(wrong)
    assert question("Tell me about Rohan")["blocks"] == []


def test_the_reply_can_have_any_shape(monkeypatch):
    finish(upload())
    for number, reply in enumerate(['{"lookups": "all"}', "{}", '{"lookups": {"tool": "result"}}']):
        monkeypatch.setattr(ai, "PROVIDERS", [("gemini", lambda prompt, reply=reply: reply)])
        assert question(f"Question {number}")["blocks"] == []


def test_nothing_is_looked_up_twice(ai_says):
    finish(upload())
    ai_says(*[look("detail", field=field) for field in ("deadline", "deadline", "documents", "branches")])
    assert [block["field"] for block in question("Everything?")["blocks"]] == ["deadline", "documents", "branches"]


def test_can_i_apply_always_shows_the_result(ai_says):
    """With only a deadline as the answer, Kabir would think that he can apply for the placement drive."""
    finish(upload())
    finish(upload("scholarship"))
    ai_says(look("detail", "n1", "deadline"), look("detail", "n2", "deadline"))
    blocks = question("Can I still apply?", "kabir")["blocks"]
    assert [(block["notice"], block.get("outcome", "deadline")) for block in blocks] == [
        ("Merit scholarship 2027", "newly_eligible"),
        ("Merit scholarship 2027", "deadline"),
        ("Campus placement drive", "not_affected"),
        ("Campus placement drive", "deadline"),
    ]
    assert [block["kind"] for block in question("What is the last date?", "kabir")["blocks"]] == ["detail", "detail"]


@pytest.mark.parametrize("text", ["What changed?", "क्या बदला है?", "काय बदलले आहे?"])
def test_the_words_help_when_the_ai_finds_nothing(ai_says, text):
    finish(upload())
    ai_says()
    reply = question(text)
    assert reply["chosen_by"] == "words"
    assert [block["field"] for block in reply["blocks"]] == ["deadline", "documents", "branches", "min_cgpa", "reporting_time"]
    assert question("Who won the cricket match?")["blocks"] == []


def test_with_many_notices_the_results_come_first():
    notices = {f"n{number}": {"notice_type": "placement"} for number in range(1, 9)}
    chosen = [look(tool, key, field) for key in notices for tool, field in (("detail", "deadline"), ("result", None))]
    kept = ask._checked(chosen, notices)
    assert len(kept) == ask.MOST
    assert [item["notice"] for item in kept if item["tool"] == "result"] == list(notices)


@pytest.mark.parametrize(
    ("text", "found"),
    [
        ("Can I still apply?", ["result", "deadline"]),
        ("What is the last date?", ["deadline"]),
        ("Which documents do I need?", ["documents", "task"]),
        ("What do I have to do?", ["task"]),
        ("I uploaded my marksheet", ["task"]),
        ("Can I apply with these marks?", ["result", "min_cgpa"]),
        ("What changed?", ["deadline", "documents", "branches", "min_cgpa", "reporting_time"]),
        ("Who won the cricket match?", []),
    ],
)
def test_it_still_works_when_both_ais_fail(text, found):
    finish(upload())
    reply = question(text)
    assert reply["chosen_by"] == "words"
    assert [block.get("field") or block["kind"] for block in reply["blocks"]] == found


def test_words_choose_the_notice_that_is_named():
    finish(upload())
    finish(upload("scholarship"))
    assert {block["notice"] for block in question("What is the scholarship deadline?")["blocks"]} == {"Merit scholarship 2027"}
    assert len(question("What is the deadline?")["blocks"]) == 2


def test_questions_we_refuse():
    assert question("   ", status=400)["detail"] == "Please type a question."
    assert "300" in question("a" * (ask.LONGEST + 1), status=400)["detail"]
    question("Hello?", "nobody", status=404)
