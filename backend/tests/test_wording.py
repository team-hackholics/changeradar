"""The AI may only choose the words before a question. It never gets the question or changes a value."""

import json

import pytest

import ai
import store
import wording

ASKED = "What time should students report?"
FIXED = f"The first notice said 9:30 AM. The new one says “in the morning”. {ASKED}"
GOOD = "Earlier the time was {0}, and now the notice only says {1}."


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
    assert question["text"] == GOOD.replace("{0}", "9:30 AM", 1).replace("{1}", "“in the morning”") + " " + ASKED
    assert question["fixed_text"] == FIXED
    sent = asked["prompts"][0].split("Texts:")[1]
    assert "9:30" not in sent and "morning”" not in sent and ASKED not in sent
    assert "Does it apply?" not in sent and yes_no["text"] == "Does it apply?"


@pytest.mark.parametrize(
    "answer",
    [
        "The notice says {1}, earlier {0}.",  # The marks changed places.
        "Earlier the time was {0}.",  # A line was dropped.
        "Earlier it was {0}, now {1}. Maybe 10:00.",  # A new number.
        "Earlier it was not {0}, now {1}.",  # A new "not".
        "Earlier it was {0}, now {1}. Is it the same?",  # A question of its own.
        "Earlier it was {0}, now {1}",  # Not a sentence.
        "Earlier it was {0}, now {1}. See http://example.com.",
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


def test_the_question_keeps_the_words_that_say_what_to_type(asked):
    ask = "What is the new limit, in rupees a year?"
    saved = revision()
    saved["questions"][0]["text"] = f"The first notice said Rs. 2,50,000 a year. The new one says “as before”. {ask}"
    asked["answer"] = "Before, the limit was {0}. Now the notice only says {1}."
    store.save(saved)
    wording.word("rev1")
    text = store.load("rev1")["questions"][0]["text"]
    assert text == f"Before, the limit was Rs. 2,50,000 a year. Now the notice only says “as before”. {ask}"
    assert "rupees" not in asked["prompts"][0].split("Texts:")[1]
