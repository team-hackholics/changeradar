"""Checks the hand-worked answers in samples/test_pairs.json against our code. No AI is used here.
`python try_pairs.py` checks that the real AI reads the same notices correctly."""

import json

import pytest

import compare
import rules
import store

FILE = json.loads((store.SAMPLES / "test_pairs.json").read_text(encoding="utf-8"))


def field(value):
    if value is None:
        return None
    vague = value == "vague"
    return {"value": None if vague else value, "page": 1, "quote": str(value), "vague": vague}


@pytest.mark.parametrize("pair", FILE["pairs"], ids=lambda pair: pair["name"])
def test_pair(pair):
    before = FILE["old_notices"][pair["old"]]["fields"]
    old = {name: field(value) for name, value in before.items()}
    new = {name: field(value) for name, value in {**before, **pair["changed"]}.items()}
    revision = {
        "changes": compare.find_changes(old, new),
        "unchanged": compare.find_unchanged(old, new),
        "questions": [],
    }
    assert {change["field"] for change in revision["changes"]} == set(pair["changed"])
    unclear = {name for name, value in pair["changed"].items() if value in (None, "vague")}
    assert {change["field"] for change in revision["changes"] if change["status"] == "needs_answer"} == unclear
    outcomes = rules.add_outcomes(revision, store.load_students())["outcomes"]
    assert {item["student_id"]: item["outcome"] for item in outcomes} == pair["outcomes"]
