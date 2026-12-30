"""A student reads the app in Hindi or Marathi. Every text needs a translation, and the notice itself never changes."""

import json
import re

import pytest
from fastapi.testclient import TestClient

import ai
import ask
import languages
import main
import store
from languages import translate
from questions import add_questions
from rules import add_outcomes
from tasks import add_tasks
from test_home import finish, setup, upload  # noqa: F401  (setup is used by every test)
from test_office_routes import many_notices

client = TestClient(main.app)
DEVANAGARI = re.compile(r"[\u0900-\u097F]")
ENGLISH = re.compile(r"\b(the|is|are|was|not|now|and|but|this|that|your?|has|have|to|for|which|any|by|does)\b", re.I)
both = pytest.mark.parametrize("language", languages.LANGUAGES)


def get(path, language):
    return client.get(path, headers={"Accept-Language": language}).json()


def check(text, language, kind="sentence"):
    """The whole text is translated, with the same numbers and the same lines from the notice."""
    shown = translate(text, language, kind, "")
    assert shown, f"No {language} for: {text}"
    numbers = r"\d+(?:[.,:]\d+)*"
    assert sorted(re.findall(numbers, shown)) == sorted(re.findall(numbers, text)), text
    assert re.findall("“[^”]*”", shown) == re.findall("“[^”]*”", text)
    ours = re.sub("“[^”]*”", "", shown)
    assert DEVANAGARI.search(ours) and not ENGLISH.search(ours), f"{text} -> {shown}"


@both
def test_every_text_about_a_placement_has_a_translation(language):
    everyone = store.load_students() + json.loads((store.SAMPLES / "extra_students.json").read_text(encoding="utf-8"))
    texts = set()
    for revision in many_notices():
        for item in revision["changes"]:
            item["status"] = "clear"
        add_tasks(add_outcomes(add_questions(revision, everyone), everyone), everyone)
        texts |= {item["reason"] for item in revision["outcomes"]} | {item["text"] for item in revision["questions"]}
        texts |= {text for task in revision["tasks"] for text in (task["title"], task["detail"])}
    assert len(texts) > 50
    for text in texts:
        check(text, language)


def pair(name):
    files = [(f"{name}_v{number}.pdf", (store.SAMPLES / f"{name}_v{number}.pdf").read_bytes()) for number in (1, 2)]
    return {"old_file": files[0], "new_file": files[1]}


@both
@pytest.mark.parametrize("path", ["/api/revisions", "/api/students/asha/notices"])
@pytest.mark.parametrize("name", ["scholarship", "exam", "internship"])
def test_the_other_kinds_of_notices_too(name, path, language):
    revision = client.post(path, files=pair(name)).json()
    texts = [item["reason"] for item in revision["outcomes"]]
    texts += [text for task in revision["tasks"] for text in (task["title"], task["detail"])]
    if revision.get("owner"):  # Students only see the questions about their own upload. The office works in English.
        texts += [item["text"] for item in revision["questions"]]
    assert texts
    for text in texts:
        check(text, language)


@pytest.mark.parametrize(
    "text",
    [
        "The exam is now about Operating Systems, which this student takes.",
        "Already applied, but the resume and photo are missing and the deadline is 4 days earlier.",
        "The exam time, hall and reporting time have changed.",
        "The rule “No backlogs, and no gap. Final year” does not stop you any more, so you can apply. Submit your resume.",
        "There is no family income limit any more, so you can apply.",
        "The family income limit is now ₹3,00,000 a year, so you can apply.",
        "This task does not count any more. Please refresh the page to see your tasks now.",
        "The first notice said “A”. The new one says “B”. Should we check this rule for every student: at most 1 active backlogs?",
        "The old notice: we could not find its date. Every notice needs a date on it.",
    ],
)
@both
def test_texts_with_many_parts(text, language):
    check(text, language)


def test_the_words_are_right():
    text = "You have already applied, but the placement drive now needs one more document. The deadline is also 4 days earlier."
    assert translate(text, "hi") == (
        "आपने पहले ही आवेदन कर दिया है, लेकिन प्लेसमेंट ड्राइव के लिए अब एक और दस्तावेज़ चाहिए। अंतिम तारीख भी अब पहले से 4 दिन जल्दी है।"
    )
    assert translate("due in 23 hours", "mr", "time_left") == "23 तास बाकी"
    assert translate("You are no longer eligible", "hi") == "अब आप योग्य नहीं हैं"


def test_a_text_we_do_not_know_stays_whole():
    """Half English and half Hindi would be worse. The office's own reply is such a text."""
    for text in ("Come to room 4. The deadline is 4 days earlier.", "Campus placement drive", ""):
        assert translate(text, "hi") == text


def test_the_same_places_in_every_translation():
    """A forgotten {number} would hide a value from the student."""
    for kind, texts in languages.TEXTS.items():
        for english, *others in texts:
            names = sorted(re.findall(r"\{\w+\}", english))
            assert all(sorted(re.findall(r"\{\w+\}", other)) == names for other in others), (kind, english)


@both
def test_the_student_sees_the_translation_and_the_line_of_the_notice(language):
    finish(upload())
    english, shown = client.get("/api/students/asha/home").json(), get("/api/students/asha/home", language)
    for before, after in zip(english["tasks"], shown["tasks"], strict=True):
        assert DEVANAGARI.search(after["title"])
        assert {**before, "title": 0, "time_left": 0} == {**after, "title": 0, "time_left": 0}
    assert DEVANAGARI.search(shown["notices"][0]["reason"])
    task = get("/api/students/asha/tasks", language)[0]
    assert DEVANAGARI.search(task["detail"]) and not DEVANAGARI.search(task["quote"])


def test_only_an_exact_wish_is_translated_and_nothing_is_saved():
    finish(upload())
    english = client.get("/api/students/asha/home").json()
    assert get("/api/students/asha/home", "hi") != english
    # A browser sends this by itself, also for the office. Only our own page sends exactly "hi" or "mr".
    assert get("/api/students/asha/home", "hi-IN,hi;q=0.9,en;q=0.8") == english
    assert get("/api/students/asha/home", "en") == english
    assert not any(DEVANAGARI.search(json.dumps(item, ensure_ascii=False)) for item in store.load_all())


def test_an_error_is_translated_too():
    reply = client.get("/api/students/nobody/home", headers={"Accept-Language": "hi", "Origin": "http://localhost:5173"})
    assert reply.status_code == 404 and reply.json() == {"detail": "यह छात्र नहीं मिला।"}
    assert reply.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_a_question_that_the_ai_worded_uses_our_own_text():
    question = {"text": "Do tell: do you fit?", "fixed_text": "Do you meet this?"}
    # Without fixed_text the page does not say "Worded by AI".
    assert languages.translate_answer(question, "hi") == {"text": "क्या आप यह शर्त पूरी करते हैं?"}
    unknown = {**question, "fixed_text": "Unknown?"}
    assert languages.translate_answer(unknown, "hi") == unknown


@pytest.mark.parametrize(
    "question, tools",
    [
        ("क्या अब भी आवेदन हो सकता है?", {"result", "detail"}),
        ("अजूनही अर्ज करता येईल का?", {"result", "detail"}),
        ("कौन से दस्तावेज़ चाहिए?", {"detail"}),
        ("कोणती कागदपत्रे लागतील?", {"detail"}),
        ("क्या बदला है?", {"changes"}),
        ("काय बदलले आहे?", {"changes"}),
        ("मुझे क्या करना है?", {"tasks"}),
        ("मला काय करायचे आहे?", {"tasks"}),
        ("मैंने मार्कशीट भेज दी है", {"finish"}),
        ("मी मार्कशीट पाठवली आहे", {"finish"}),
    ],
)
def test_a_question_in_hindi_or_marathi_works_without_the_ai(question, tools, monkeypatch):
    finish(upload())
    monkeypatch.setattr(ai, "PROVIDERS", [])
    assert {lookup["tool"] for lookup in ask.answer("asha", question)["lookups"]} == tools


def test_every_message_about_a_scan_is_translated():
    """These come from scan.py and reader.py, and a student who uploads a notice can get each one."""
    from pathlib import Path

    import reader
    import scan

    texts = [text for module in (reader, scan) for text in re.findall(r'(?:UnreadableNotice|ScanProblem)\("(.+?)"\)', Path(module.__file__).read_text("utf-8"))]
    assert len(texts) >= 8
    for text in texts:
        for language in ("hi", "mr"):
            for sentence in (text, f"The new notice: {text}"):
                translated = translate(sentence, language)
                assert not re.search(r"\b(we|this|please|could|scan|it)\b", translated, re.I), translated
