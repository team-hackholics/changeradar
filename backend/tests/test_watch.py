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
    monkeypatch.setattr(watch, "_downloads", {})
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


COLLEGE_PAGE = """
<header><ul><li><a href="/Regulations.pdf">Regulations</a><li><a href="/old-menu.pdf">Old</a></ul>
<nav><a href="/menu.pdf">Notice for the menu</a></nav></header>
<main><article><header><h2><a href="/n/exam-revised.pdf">Semester exam</a></h2></header></article>
<a href="/n/2.pdf">List of students who have not applied</a>
<a href="/n/fee-structure-2026.pdf">Fees</a> <a href="/n/exam.pdf"><b>Download</b> Now</a>
<a href="http://www.college.example/n/unsafe.pdf">Old link</a> <a href="https://www.college.example/n/www.pdf">Drive</a></main>
<footer><a href="/privacy.pdf">Privacy</a></footer>
"""


def test_menus_and_other_files_are_left_out():
    """The first PDFs on a real college page are fees, rules and forms, and some files are lists of students."""
    names = [link.rsplit("/", 1)[1] for link in watch._pdf_links("https://college.example/", COLLEGE_PAGE)]
    assert names == ["exam-revised.pdf", "exam.pdf", "www.pdf"]
    # A page that has its notices in a menu still works.
    assert len(watch._pdf_links("https://college.example/", '<nav><a href="a.pdf">Drive</a><a href="rules.pdf">x</a></nav>')) == 1


@pytest.fixture
def website(monkeypatch):
    """A made-up college website. It returns its files, and a list of what was asked."""
    import httpx

    monkeypatch.setenv("NOTICE_PAGE", "https://college.example/notices")
    files, asked, real = {}, [], httpx.Client

    def answer(request):
        path = request.url.path
        if path not in files:
            return httpx.Response(404)
        data = files[path]
        if isinstance(data, str):
            return httpx.Response(302, headers={"location": data})
        mark = f'"{len(data)}"'
        same = request.headers.get("if-none-match") == mark
        asked.append((path, "same" if same else "sent"))
        return httpx.Response(304) if same else httpx.Response(200, content=data, headers={"etag": mark})

    monkeypatch.setattr(httpx, "Client", lambda **options: real(transport=httpx.MockTransport(answer), **options))
    return files, asked


def test_a_file_is_downloaded_again_only_if_it_changed(website):
    files, asked = website
    files |= {"/notices": b'<a href="/n/exam.pdf">Exam</a>', "/n/exam.pdf": sample("exam_v1.pdf")}
    watch.check()
    watch.check()
    assert [how for path, how in asked if path == "/n/exam.pdf"] == ["sent", "same"]
    assert (watch.status()["files"], saved()) == (1, [])
    files["/n/exam.pdf"] = sample("exam_v2.pdf")  # The college replaced the file, and kept its name.
    files["/notices"] += b'<a href="/n/first.pdf">Exam, first version</a>'
    files["/n/first.pdf"] = sample("exam_v1.pdf")
    watch.check()
    assert len(saved()) == 1
    files["/notices"] = b"No notices"
    watch.check()
    assert watch._downloads == {}


def test_a_website_can_say_no(website):
    files, asked = website
    files |= {"/robots.txt": b"User-agent: *\nDisallow: /notices", "/notices": b"x"}
    watch.check()
    assert watch.status()["notes"] == ["This website does not allow automatic visitors on its notice page."]
    files["/robots.txt"] = b"User-agent: *\nDisallow: /private/"
    files["/notices"] = b'<a href="/private/a.pdf">A</a><a href="/n/b.pdf">B</a>'
    files |= {"/private/a.pdf": sample("exam_v1.pdf"), "/n/b.pdf": sample("exam_v1.pdf")}
    watch.check()
    assert watch.status()["files"] == 1 and not any(path.startswith("/private") for path, _ in asked)


def test_a_page_that_moved(website):
    files, _ = website
    files |= {"/notices": "https://www.college.example/new/list", "/new/list": b'<a href="b.pdf">B</a>'}
    files |= {"/new/b.pdf": sample("exam_v1.pdf")}
    watch.check()
    assert (watch.status()["files"], watch.status()["notes"]) == (1, [])


def test_a_file_from_another_website_is_not_used(website):
    files, _ = website
    files |= {"/notices": b'<a href="/n/b.pdf">B</a>', "/n/b.pdf": "https://other.example/c.pdf", "/c.pdf": sample("exam_v1.pdf")}
    watch.check()
    assert watch.status()["files"] == 0


def test_many_other_files_give_one_line(website):
    files, _ = website
    names = [f"/n/{number}.pdf" for number in range(5)]
    files["/notices"] = "".join(f'<a href="{name}">x</a>' for name in names).encode()
    files |= {name: b"not a pdf " + name.encode() for name in names}
    watch.check()
    [note] = watch.status()["notes"]
    assert note == "5 files on the page are not notices that we can use. For example, 0.pdf: This file is not a PDF."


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
