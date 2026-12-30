"""The AI may only choose the words of a question. It never gets or changes a value."""

import json

import pytest

import ai
import store
import wording

FIXED = "The first notice said 9:30 AM. The new one says “in the morning”. What time should students report?"
GOOD = "Earlier the time was {0}, and now the notice only says {1}. At what time should students report?"


def revision():
    return {
        "id": "rev1",
        "changes": [{"id": "c_reporting_time", "status": "needs_answer"}, {"id": "c_min_cgpa", "status": "needs_answer"}],
        "questions": [
            {"id": "q_reporting_time", "change_id": "c_reporting_time", "answer_type": "time", "answer": None, "text": FIXED},
            {"id": "q_min_cgpa", "change_id": "c_min_cgpa", "answer_type": "yes_no", "answer": None, "text": "Does it apply?"},
        ],
    }


@pytest.fixture
def asked(monkeypatch):
    """A made-up AI. Put the answer in asked["answer"], and read the prompts from asked["prompts"]."""
    seen = {"answer": GOOD, "prompts": []}

    def reply(prompt):
        seen["prompts"].append(prompt)
        return json.dumps({"questions": {"q_reporting_time": seen["answer"]}})

    monkeypatch.setattr(ai, "PROVIDERS", [("made up", reply)])
    return seen


def test_values_and_quotes_are_hidden_from_the_ai_and_put_back(asked):
    store.save(revision())
    wording.word("rev1")
    question, yes_no = store.load("rev1")["questions"]
    assert question["text"] == GOOD.replace("{0}", "9:30 AM", 1).replace("{1}", "“in the morning”")
    assert question["fixed_text"] == FIXED
    sent = asked["prompts"][0].split("Texts:")[1]
    assert "9:30" not in sent and "morning”" not in sent
    assert "Does it apply?" not in sent and yes_no["text"] == "Does it apply?"


@pytest.mark.parametrize(
    "answer",
    [
        "The notice says {1}, earlier {0}. What time?",  # The marks changed places.
        "Earlier the time was {0}. What time should students report?",  # A line was dropped.
        "Earlier it was {0}, now {1}. Should students report at 10:00?",  # A new number.
        "Earlier it was not {0}, now {1}. What time?",  # A new "not".
        "Earlier it was {0}, now {1}. Type the time.",  # Not a question.
        "Earlier it was {0}, now {1}. See http://example.com for the time?",
        None,
    ],
)
def test_a_rewrite_that_may_change_the_meaning_is_thrown_away(asked, answer):
    asked["answer"] = answer
    store.save(revision())
    wording.word("rev1")
    question = store.load("rev1")["questions"][0]
    assert question["text"] == FIXED and question["fixed_text"] == FIXED


def test_the_value_of_a_number_rule_is_hidden_too():
    text = "The first notice said 7.0. The new one says “good marks”. What is the new minimum CGPA?"
    hidden, pieces = wording.hide(text)
    assert hidden == "The first notice said {0}. The new one says {1}. What is the new minimum CGPA?"
    assert pieces == ["7.0", "“good marks”"]


def test_no_ai_or_a_broken_answer_keeps_the_fixed_question(monkeypatch):
    def broken(prompt):
        raise RuntimeError("no internet")

    monkeypatch.setattr(ai, "PROVIDERS", [("made up", broken)])
    store.save(revision())
    wording.word("rev1")
    question = store.load("rev1")["questions"][0]
    assert question["text"] == FIXED and "fixed_text" not in question


def test_nothing_starts_without_an_ai_key(monkeypatch):
    started = []
    monkeypatch.setattr(wording.threading, "Thread", lambda **options: started.append(options))
    wording.later(revision())
    assert started == []


def test_the_new_words_stay_after_the_office_answers():
    from questions import add_questions

    change = {
        "id": "c_reporting_time",
        "field": "reporting_time",
        "status": "needs_answer",
        "resolved_value": None,
        "vague": True,
        "old": {"value": "09:30", "quote": "Report at 9:30 AM", "page": 1},
        "new": {"value": None, "quote": "Report in the morning", "page": 1},
    }
    saved = {"id": "rev1", "changes": [change], "questions": []}
    question = add_questions(saved, [])["questions"][0]
    question["fixed_text"], question["text"] = question["text"], "Easier words?"
    again = add_questions(saved, [])["questions"][0]
    assert again["text"] == "Easier words?" and again["fixed_text"] == question["fixed_text"]
