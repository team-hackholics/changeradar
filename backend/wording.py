"""Asks the AI to put the explanation in the office's questions in plainer English.

Only the part before the question is sent. The last sentence, the question itself, is never reworded, because
words like "in rupees a year" decide what the office types. It is made from the two notices, so nothing about
any student is in it. The dates, values and quoted lines are hidden from the AI and put back afterwards.
The yes or no questions are never reworded, because they decide who can still apply.
"""

import json
import logging
import os
import re
import threading

import ai
import store

PROMPT = """You help a college office. Each text below explains why they must type a value that a notice does not give clearly.
Rewrite each text in short, plain English that is easy to read.

Rules:
- Marks like {0} and {1} stand for values and quoted lines. Use each of them exactly once, in the same order, unchanged.
- Do not add facts, numbers or examples. Do not guess the missing value.
- Do not ask a question. The question comes after your text.
Return only JSON, like {"questions": {"q_deadline": "the new text"}}.

Texts:
"""

# A quoted line, or the value in "The first notice said 7.0."
PROTECTED = re.compile(r"“[^”]*”|(?<=^The first notice said )(?!“).+?(?=\. (?:The new one|We could not))")
MARK = re.compile(r"\{\d+\}")

log = logging.getLogger("changeradar")


def is_on() -> bool:
    return bool(os.getenv("GEMINI_API_KEY") or os.getenv("GROQ_API_KEY"))


def waiting(revision: dict) -> list[dict]:
    """The questions that can still get better words."""
    approved = {change["id"] for change in revision["changes"] if change["status"] == "approved"}
    return [
        question
        for question in revision["questions"]
        if question["answer_type"] != "yes_no"
        and question["answer"] is None
        and "fixed_text" not in question  # The AI has had its turn.
        and question["change_id"] not in approved
    ]


def later(revision: dict) -> None:
    """Start in the background, so nobody waits for the AI. Call this while you hold store.lock."""
    if is_on() and waiting(revision):
        threading.Thread(target=word, args=(revision["id"],), daemon=True).start()


def word(revision_id: str) -> None:
    try:
        with store.lock:  # The caller saves before it lets go of the lock, so the notice is there now.
            texts = {question["id"]: question["text"] for question in waiting(store.load(revision_id))}
        if not texts:
            return
        parts = {question_id: split(text) for question_id, text in texts.items()}
        hidden = {question_id: hide(explanation) for question_id, (explanation, _) in parts.items()}
        sent = {question_id: text for question_id, (text, _) in hidden.items()}
        answers = ai.ask_json(PROMPT + json.dumps(sent, ensure_ascii=False), needs="questions")["questions"]
        with store.lock:
            revision = store.load(revision_id)
            for question in waiting(revision):
                if question["text"] != texts.get(question["id"]):
                    continue
                question["fixed_text"] = question["text"]
                if new := restore(answers.get(question["id"]), *hidden[question["id"]]):
                    question["text"] = f"{new} {parts[question['id']][1]}"
            store.save(revision)
    except Exception as error:  # The office can always use the fixed question.
        log.warning("The questions keep their fixed wording: %s", type(error).__name__)


def split(text: str) -> tuple[str, str]:
    """The explanation, and the question that follows it."""
    explanation, dot, asked = text.rpartition(". ")
    return explanation + dot.strip(), asked


def hide(text: str) -> tuple[str, list[str]]:
    """Swap every value and quoted line for a mark like {0}."""
    pieces = PROTECTED.findall(text)
    numbers = iter(range(len(pieces)))
    return PROTECTED.sub(lambda _: f"{{{next(numbers)}}}", text), pieces


def restore(new, hidden: str, pieces: list[str]) -> str | None:
    """The AI's text with the values put back, or None if it may have changed what the question means."""
    if not isinstance(new, str):
        return None
    new = " ".join(new.split())
    marks = [f"{{{number}}}" for number in range(len(pieces))]
    if (
        MARK.findall(new) != marks
        or _digits(new) != _digits(hidden)  # No new numbers.
        or _negations(new) != _negations(hidden)  # "did not mention" must not become "did mention".
        or not new.endswith(".")
        or "?" in new
        or len(new) > len(hidden) + 80
        or "http" in new.lower()
        or "“" in new
        or '"' in new
    ):
        return None
    for mark, piece in zip(marks, pieces):
        new = new.replace(mark, piece)
    return new


def _digits(text: str) -> list[str]:
    return sorted(re.findall(r"\d", MARK.sub("", text)))


def _negations(text: str) -> int:
    return len(re.findall(r"\b(?:not|no|never)\b|n['’]t\b", text.lower()))
