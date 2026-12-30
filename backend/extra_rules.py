"""Rules about who may apply that are not one of our fields, for example "No active backlogs".

The AI only suggests such a rule, with its line. The office confirms it, and then plain code applies it:
- If the student records have what we need, the code compares it, for example the number of backlogs.
- If not, for example for a passport, the office writes who does not meet the rule.

In a revision, each rule is one more field. Its name starts with "x_", and its value is a dictionary:
`fact` and `value` are what the rule asks for. `text` is what the pages show. `confirmed` is there once
the office answered, together with `off` (this is not a rule) or `not_met` (the students the office named).
"""

import hashlib
import re

import in_line

PREFIX = "x_"
OTHER = "x_other_"
MOST = 8  # Rules in one notice.

# What we know about each student: the label on the pages, the name in a sentence, and what a value means.
FACTS = {
    "active_backlogs": ("active backlogs", "backlog rule"),
    "study_year": ("year of study", "year rule"),
    "class_10": ("class 10 marks", "class 10 rule"),
    "class_12": ("class 12 marks", "class 12 rule"),
}
YEARS = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4, "final": 4}
# With these words a rule is more than one number, or only a wish. Then the office decides who meets it.
_NOT_SIMPLE = re.compile(
    r"\b(except|excluding|unless|if|or|either|prefer\w*|desirable|onwards?|below|up to|history|ever|dead|closed|cleared|past|one|two|three|four|five|single)\b",
    re.I,
)
_CLASS = {
    "class_10": re.compile(r"\b(?:class|std\.?|standard)\s*(?:10(?:th)?|x)\b|\b10th\b|\bssc\b", re.I),
    "class_12": re.compile(r"\b(?:class|std\.?|standard)\s*(?:12(?:th)?|xii)\b|\b12th\b|\bhsc\b", re.I),
}


def is_extra(field: str) -> bool:
    return field.startswith(PREFIX)


def fields_in(revision: dict) -> tuple[str, ...]:
    names = [change["field"] for change in revision["changes"]] + list(revision.get("unchanged", {}))
    return tuple(name for name in names if is_extra(name))


def label(field: str) -> str:
    fact = field.removeprefix(PREFIX)
    return f"rule about {FACTS[fact][0]}" if fact in FACTS else "other rule"


# Reading


def from_answer(found, notice, find_page) -> dict[str, dict]:
    """The rules that the AI found, as fields. They are always vague, because the office must confirm each one."""
    rules = {}
    for item in found if isinstance(found, list) else []:
        if not isinstance(item, dict) or len(rules) == MOST:
            continue
        quote = " ".join(str(item.get("quote") or "").split())
        if not quote:
            continue
        page = find_page(quote, notice.pages)
        if page:  # The AI may cut "No active backlogs, except in semester 1" short.
            quote = max(in_line.full_sentences(quote, notice.pages[page - 1]), key=len, default=quote)
        fact, value = item.get("fact"), item.get("value")
        if not (page and _is_in_line(quote, fact, value)) or f"{PREFIX}{fact}" in rules:
            fact = value = None
        name = PREFIX + fact if fact else OTHER + hashlib.sha256(quote.lower().rstrip(". ").encode()).hexdigest()[:8]
        rules[name] = {"value": {"fact": fact, "value": value, "text": _text(fact, value)}, "page": page, "quote": quote, "vague": True}
    return rules


def _text(fact: str | None, value) -> str:
    if fact == "active_backlogs":
        return f"At most {value} active backlogs" if value else "No active backlogs"
    if fact == "study_year":
        return f"Only year {value}"
    if fact:
        return f"At least {value:g}% in {fact.replace('_', ' ')}"
    return "The office checks this"


def _is_in_line(line: str, fact, value) -> bool:
    """Is this simple rule really what the line says? When we are not sure, we say no."""
    if not isinstance(fact, str) or fact not in FACTS or isinstance(value, bool) or not isinstance(value, int | float):
        return False
    if _NOT_SIMPLE.search(line):
        return False
    numbers = {float(number) for number in re.findall(r"\d+(?:\.\d+)?", line)}
    if fact == "active_backlogs":
        if not re.search(r"backlog|arrear|\bkts?\b|\batkt\b", line, re.I) or value != int(value):
            return False
        if value == 0:
            return numbers <= {0} and bool(re.search(r"\b(no|not|cannot|zero|nil|without|0)\b", line, re.I))
        return numbers == {value} and bool(re.search(r"most|more than|maximum|max\b", line, re.I))
    if fact == "study_year":
        named = {number for word, number in YEARS.items() if re.search(rf"\b{word}[\s-]year\b", line, re.I)}
        return named == {value} and numbers <= {value} and not re.search(r"\b(not|no|cannot|above)\b", line, re.I)
    percents = {float(number) for number in re.findall(r"(\d+(?:\.\d+)?)\s*(?:%|percent|per cent)", line, re.I)}
    return percents == {value} and bool(_CLASS[fact].search(line)) and not re.search(r"\bCGPA\b", line, re.I)


def _same_rule(one: dict, two: dict) -> bool:
    return (one["fact"], one["value"]) == (two["fact"], two["value"])


def keep_confirmed(old: dict, new: dict) -> dict:
    """The new fields. A rule that the office confirmed in an earlier version is not asked again if it is still the same."""
    kept = dict(new)
    for name, found in new.items():
        before = old.get(name)
        if is_extra(name) and before and before["value"] and before["value"].get("confirmed") and _same_rule(before["value"], found["value"]):
            kept[name] = {**found, "value": before["value"], "vague": False}
    return kept


def is_gone(old: dict | None, new: dict | None) -> bool:
    """The office said that this is not a rule, and now the line is gone too."""
    return bool(new is None and old and old["value"] and old["value"].get("off"))


# Applying


def is_known(student: dict, rule: dict) -> bool:
    """Can we tell if this student meets the rule?"""
    return bool(rule.get("off")) or "not_met" in rule or (rule["fact"] is not None and student.get(rule["fact"]) is not None)


def meets(student: dict, rule: dict) -> bool:
    if rule.get("off"):
        return True
    if "not_met" in rule:
        return student["id"] not in rule["not_met"]
    if not is_known(student, rule):
        return False
    if rule["fact"] == "active_backlogs":
        return student["active_backlogs"] <= rule["value"]
    if rule["fact"] == "study_year":
        return student["study_year"] == rule["value"]
    return student[rule["fact"]] >= rule["value"]


def suggestion(change: dict) -> dict:
    """What the office has to confirm. If the new notice leaves the rule out, it is the old rule."""
    return change["new"]["value"] or change["old"]["value"]


def old_rule(change: dict) -> dict | None:
    """The rule in the old notice. If nobody confirmed it back then, the office's answer now is about that one too."""
    old, new, answer = change["old"]["value"], change["new"]["value"], change["resolved_value"]
    if old is None or old.get("confirmed"):
        return old
    if answer is None:
        return old if old["fact"] else None
    if new is None:
        return old if answer.get("off") and old["fact"] else answer
    return answer if _same_rule(old, new) else old


def quote(revision: dict, field: str) -> str:
    """The line of this rule, to use inside a sentence."""
    change = next((item for item in revision["changes"] if item["field"] == field), None)
    if change:
        line = change["new"]["quote"] or change["old"]["quote"]
    else:
        line = ((revision.get("fields") or {}).get(field) or {}).get("quote", "")
    return line.rstrip(". ")


def name(revision: dict, field: str) -> str:
    fact = field.removeprefix(PREFIX)
    return FACTS[fact][1] if fact in FACTS else f"rule “{quote(revision, field)}”"


def for_students(value):
    """What a student may see. `not_met` has the ids of other students, so only the text goes out."""
    return value["text"] if isinstance(value, dict) else value


# Asking the office


def _needs_names(change: dict, students: list[dict]) -> bool:
    return not all(is_known(student, suggestion(change)) for student in students)


def question(revision: dict, change: dict, students: list[dict]) -> tuple[str, str]:
    """The type of the answer, and the text."""
    old, new, rule = change["old"], change["new"], suggestion(change)
    line = f"“{quote(revision, change['field'])}”"
    if new["value"] is None:
        now = f"The first notice said {line}. The new one does not mention it."
    elif new["page"] is None:
        now = f"The AI found the rule {line}, but we could not find this line in the notice."
    elif old["value"] and _same_rule(old["value"], new["value"]):
        now = f"Both notices say {line}."
    elif old["value"]:
        now = f"The first notice said “{old['quote'].rstrip('. ')}”. The new one says {line}."
    else:
        now = f"The new notice also says {line}."

    if _needs_names(change, students):
        if revision.get("owner"):
            return "yes_no", f"{now} Do you meet this?"
        if any(is_known(student, rule) for student in students):
            return "text", f"{now} Some students have no record for this. Which of those do not meet it? Write their names, or “none”."
        return "text", f"{now} We have no records for this. Which students do not meet it? Write their names, or “none”."
    if new["value"] is None:
        return "yes_no", f"{now} Does this rule still count?"
    return "yes_no", f"{now} Should we check this rule for every student: {rule['text'][0].lower()}{rule['text'][1:]}?"


def read_answer(revision: dict, change: dict, students: list[dict], answer) -> tuple[dict, str]:
    """The confirmed rule, and the answer to show. Raises ValueError with a message for the office."""
    rule, reply = suggestion(change), " ".join(str(answer).split())
    names_needed = _needs_names(change, students)
    if names_needed and not revision.get("owner"):
        typed = [] if reply.lower() == "none" else [item.strip() for item in reply.split(",") if item.strip()]
        if not typed and reply.lower() != "none":
            raise ValueError("Please write the names, or none.")
        chosen = [_find(item, students) for item in typed]
        # Where we do have a record, it still counts, so the office does not have to look those students up.
        by_record = [student["id"] for student in students if is_known(student, rule) and not meets(student, rule)]
        not_met = list(dict.fromkeys(by_record + [student["id"] for student in chosen]))
        return _confirmed(rule, not_met=not_met), ", ".join(dict.fromkeys(typed)) or "none"

    if reply.lower() not in ("yes", "no"):
        raise ValueError("Please answer yes or no.")
    yes = reply.lower() == "yes"
    if names_needed:
        return _confirmed(rule, not_met=[] if yes else [revision["owner"]]), reply.lower()
    return _confirmed(rule) if yes else _confirmed(rule, off=True, text="Not a rule"), reply.lower()


def _find(typed: str, students: list[dict]) -> dict:
    """The student with this name or id. A wrong guess here would decide who can apply, so we never guess."""
    text = " ".join(typed.lower().split())
    found = [student for student in students if student["id"] == text] or [student for student in students if student["name"].lower() == text]
    if len(found) > 1:
        raise ValueError(f"More than one student is called “{typed}”. Please write the id: {', '.join(student['id'] for student in found)}.")
    if not found:
        names = [student["name"] for student in students]
        more = f" and {len(names) - 10} more" if len(names) > 10 else ""
        raise ValueError(f"We do not know “{typed}”. Please use: {', '.join(names[:10])}{more}.")
    return found[0]


def _confirmed(rule: dict, **more) -> dict:
    return {**rule, "confirmed": True, **more}
