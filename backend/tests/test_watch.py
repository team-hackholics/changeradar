"""The agent finds a revised notice by itself. It only ever makes a draft, and never guesses which notices belong together."""

import pytest
from fastapi.testclient import TestClient

import ai
import home
import main
import noticeboard
import store
import upload
import watch
from test_home import approve, call, finish, mine

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setattr(ai, "PROVIDERS", [])  # The saved readings of the sample notices.
    monkeypatch.setenv("DEMO_NOW", "2027-01-09T18:00:00+05:30")
    monkeypatch.setattr(noticeboard, "_added", {})
    monkeypatch.setattr(watch, "_readings", {})
    monkeypatch.setattr(watch, "_refused", {})
    monkeypatch.setattr(watch, "_last", {"checked_at": None, "files": 0, "notes": []})


def sample(name):
    return (store.SAMPLES / name).read_bytes()


@pytest.fixture
def page(monkeypatch):
    """A notice page with these sample files."""

    def show(*names):
        monkeypatch.setattr(watch, "_fetch", lambda: [(name, sample(name)) for name in names])

    return show


def saved():
    return [item for item in store.load_all() if item["status"] != "archived"]


def test_nothing_new():
    status = call("POST", "watch/check")
    assert (status["files"], status["found"], status["notes"], saved()) == (3, [], [], [])
    assert status["checked_at"]


def test_the_whole_story():
    call("POST", "watch/check")
    call("POST", "watch/demo")
    found = call("POST", "watch/check")["found"]
    assert [(item["title"], item["file_name"]) for item in found] == [("Semester exam", "exam_v2.pdf")]

    (revision,) = saved()
    assert revision["status"] == "draft"
    assert [entry["who"] for entry in revision["log"]] == ["ChangeRadar", "ChangeRadar"]
    assert revision["log"][0]["what"] == "Found exam_v2.pdf on the notice page, and compared it with exam_v1.pdf"
    office = call("GET", "home")
    assert office["watch"]["found"][0]["id"] == revision["id"]
    assert office["notices"][0]["needs"] == "publish"
    assert office["notices"][0]["steps"][0]["text"].startswith("Found exam_v2.pdf on the notice page, compared it with")
    assert mine("meera")["tasks"] == []  # Students hear nothing before the office approves.

    call("POST", f"revisions/{revision['id']}/publish")
    for question in revision["questions"]:
        value = {"yes_no": "yes", "datetime": "2027-01-18T14:00:00+05:30"}[question["answer_type"]]
        call("POST", f"revisions/{revision['id']}/questions/{question['id']}", json={"answer": value})
    approve(revision)
    assert mine("meera")["notices"][0]["outcome"] == "new_task"


def test_it_is_found_once():
    call("POST", "watch/demo")
    for _ in range(3):
        watch.check()
    assert len(saved()) == 1


def test_the_demo_can_start_again():
    call("POST", "watch/demo")
    watch.check()
    first = saved()[0]["id"]
    call("POST", f"revisions/{first}/publish")
    call("POST", "watch/demo")
    assert saved() == []
    watch.check()
    assert [(item["id"], item["status"]) for item in saved()] == [("rev2", "draft")]
    assert store.load(first)["status"] == "archived"


def test_other_notices_stay_when_the_demo_starts_again():
    placement = call("POST", "sample")
    call("POST", "watch/demo")
    assert store.load(placement["id"])["status"] == "draft"


def test_a_notice_the_office_already_uploaded(page):
    call("POST", "sample")
    page("notice_v1.pdf", "notice_v2.pdf")
    watch.check()
    assert len(saved()) == 1


def test_a_third_version_follows_the_published_one(page):
    page("notice_v1.pdf", "notice_v2.pdf")
    watch.check()
    first = saved()[0]
    page("notice_v3.pdf", "notice_v2.pdf", "notice_v1.pdf")
    watch.check()
    assert len(saved()) == 1
    assert "Publish the earlier version first" in watch.status()["notes"][0]

    call("POST", f"revisions/{first['id']}/publish")
    finish(first)
    watch.check()
    third = next(item for item in saved() if item["id"] != first["id"])
    assert (third["previous_revision_id"], third["status"], third["found_on_page"]) == (first["id"], "draft", True)
    assert watch.status()["notes"] == []
    page("notice_v2.pdf", "notice_v1.pdf")  # The page went back to an older version.
    watch.check()
    assert len(saved()) == 2


def test_only_the_newest_two_are_compared(page):
    page("notice_v2.pdf", "notice_v3.pdf", "notice_v1.pdf")
    watch.check()
    (revision,) = saved()
    assert (revision["old_notice"]["file_name"], revision["new_notice"]["file_name"]) == ("notice_v2.pdf", "notice_v3.pdf")


def reading(title="Semester exam", subject="Mathematics", date="2027-01-02", file="a"):
    fields = {"subject": {"value": subject, "page": 1, "quote": subject, "vague": False}}
    return {"notice_type": "exam", "title": title, "fields": fields, "notice_date": date, "file": file * 64}


def pair(monkeypatch, one, two):
    monkeypatch.setattr(watch, "_fetch", lambda: [("one.pdf", b"one"), ("two.pdf", b"two")])
    monkeypatch.setattr(upload, "read_notice", lambda name, data: {b"one": one, b"two": two}[data])
    made = []
    monkeypatch.setattr(upload, "save_pair", lambda *parts: made.append((parts[0], parts[2])))
    watch.check()
    return made


@pytest.mark.parametrize(
    ("one", "two", "made"),
    [
        (reading(), reading(date="2027-01-05", file="b"), [("one.pdf", "two.pdf")]),
        (reading(date="2027-01-05"), reading(file="b"), [("two.pdf", "one.pdf")]),
        (reading(), reading(title="Revised notice: Semester Exam", date="2027-01-05", file="b"), [("one.pdf", "two.pdf")]),
        (reading(), reading(subject="Physics", date="2027-01-05", file="b"), []),
        (reading(), reading(title="Practical exam", date="2027-01-05", file="b"), []),
        (reading(), reading(file="b"), []),
    ],
)
def test_which_notices_belong_together(monkeypatch, one, two, made):
    assert pair(monkeypatch, one, two) == made


def test_two_versions_with_the_same_date_are_not_guessed(monkeypatch):
    assert pair(monkeypatch, reading(), reading(file="b")) == []
    assert "have the same date" in watch.status()["notes"][0]


def test_a_bad_file_does_not_stop_the_others(monkeypatch):
    names = ["exam_v1.pdf", "exam_v2.pdf"]
    monkeypatch.setattr(watch, "_fetch", lambda: [("poster.pdf", b"not a pdf")] + [(name, sample(name)) for name in names])
    watch.check()
    assert watch.status()["notes"] == ["poster.pdf: This file is not a PDF."]
    assert len(saved()) == 1


def test_the_ai_reads_each_file_once(page, monkeypatch):
    read, count = upload.read_notice, []
    monkeypatch.setattr(upload, "read_notice", lambda name, data: count.append(name) or read(name, data))
    page("exam_v1.pdf", "scholarship_v1.pdf")
    for _ in range(3):
        watch.check()
    assert len(count) == 2


def test_a_busy_ai_is_tried_again(page, monkeypatch):
    page("exam_v1.pdf", "exam_v2.pdf")
    read = upload.read_notice

    def busy(*_):
        raise ai.AIError("busy")

    monkeypatch.setattr(upload, "read_notice", busy)
    watch.check()
    assert "the AI was busy" in watch.status()["notes"][0]
    monkeypatch.setattr(upload, "read_notice", read)
    watch.check()
    assert (watch.status()["notes"], len(saved())) == ([], 1)


# A real page


def test_only_pdfs_from_the_same_website():
    links = "".join(
        f'<a href="{link}">x</a>'
        for link in ["a.pdf", "/b.PDF", "a.pdf#page=2", "https://other.example/c.pdf", "http://college.example/d.pdf", "e.html", "file:///f.pdf", "http://[bad.pdf"]
    )
    assert watch._pdf_links("https://college.example/notices/", links) == [
        "https://college.example/notices/a.pdf",
        "https://college.example/b.PDF",
    ]
    many = "".join(f'<a href="{number}.pdf">x</a>' for number in range(40))
    assert len(watch._pdf_links("https://college.example/", many)) == watch.MOST


def test_a_real_page_is_downloaded(monkeypatch):
    import httpx

    monkeypatch.setenv("NOTICE_PAGE", "https://college.example/notices")
    files = {"/notices": b'<a href="/n/exam%20v1.pdf">1</a><a href="/n/gone.pdf">2</a>', "/n/exam v1.pdf": sample("exam_v1.pdf")}
    real = httpx.Client

    def answer(request):
        data = files.get(request.url.path)
        return httpx.Response(200, content=data) if data else httpx.Response(404)

    monkeypatch.setattr(httpx, "Client", lambda **options: real(transport=httpx.MockTransport(answer), **options))
    watch.check()
    status = watch.status()
    assert (status["name"], status["demo"], status["files"], status["notes"]) == ("college.example", False, 1, [])
    assert client.post("/api/watch/demo").status_code == 409
    del files["/notices"]
    watch.check()
    assert watch.status()["notes"] == ["The notice page could not be opened."]


# The made-up page


def test_the_made_up_page():
    assert "exam_v2.pdf" not in client.get("/notice-page").text
    assert client.get("/notice-page/exam_v2.pdf").status_code == 404
    noticeboard.put_out_revised()
    assert "exam_v2.pdf" in client.get("/notice-page").text
    assert client.get("/notice-page/exam_v2.pdf").content == sample("exam_v2.pdf")
    for name in ("students.json", "..%2Fstudents.json", "notice_v2.pdf"):
        assert client.get(f"/notice-page/{name}").status_code == 404


def test_the_home_page_only_reads():
    noticeboard.put_out_revised()
    home.office()
    assert saved() == []
