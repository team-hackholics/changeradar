"""Tesseract is replaced here, so these run anywhere. `python try_scans.py` uses the real one."""

from datetime import date
from io import BytesIO

import pymupdf
import pytest
from PIL import Image, ImageDraw

import reader
import scan


def picture_pdf(pages=1) -> bytes:
    picture = BytesIO()
    Image.new("L", (300, 400), 255).save(picture, "PNG")
    document = pymupdf.open()
    for _ in range(pages):
        page = document.new_page()
        page.insert_image(page.rect, stream=picture.getvalue())
    return document.tobytes()


def words(*lines, score=95.0, **scores):
    """`_40=50` gives the word "40" a score of 50."""
    return [(word, scores.get(f"_{word}", score), n) for n, line in enumerate(lines) for word in line.split()]


@pytest.fixture
def tesseract(monkeypatch):
    def answers(first, second=None):
        queue = [first, second or first]
        monkeypatch.setattr(scan.shutil, "which", lambda name: name)
        monkeypatch.setattr(scan, "_read", lambda image: queue.pop(0))
        return reader.read_pdf(picture_pdf())

    return answers


def cgpa(notice, value=7.5, quote="Minimum CGPA: 7.5"):
    return reader.check_field("min_cgpa", {"value": value, "quote": quote, "vague": False}, notice)


def test_a_clear_scan_is_read(tesseract):
    notice = tesseract(words("Open to: Computer", "Minimum CGPA: 7.5"))
    assert notice.scanned and notice.pages == ["Open to: Computer\nMinimum CGPA: 7.5"]
    assert cgpa(notice) == {"value": 7.5, "page": 1, "quote": "Minimum CGPA: 7.5", "vague": False}


def test_an_unsure_number_goes_to_the_office(tesseract):
    assert cgpa(tesseract(words("Minimum CGPA: 7.5", **{"_7.5": 80.0})))["vague"]


def test_two_readings_that_disagree_go_to_the_office(tesseract):
    found = cgpa(tesseract(words("Minimum CGPA: 7.5"), words("Minimum CGPA: 1.5")))
    assert found["vague"] and found["value"] is None and found["quote"] == "Minimum CGPA: 7.5"


def test_a_doubt_on_another_line_changes_nothing(tesseract):
    assert not cgpa(tesseract(words("Page 40 of notes", "Minimum CGPA: 7.5", _40=10.0)))["vague"]


@pytest.mark.parametrize("found", [[], words("a b c d", score=40.0)])
def test_a_blurry_scan_is_refused(tesseract, found):
    with pytest.raises(reader.UnreadableNotice, match="too blurry, or not in English"):
        tesseract(found)


def test_a_blurry_scan_is_only_read_once(monkeypatch):
    sizes = []
    monkeypatch.setattr(scan.shutil, "which", lambda name: name)
    monkeypatch.setattr(scan, "_read", lambda image: sizes.append(image.size) or words("a b c d", score=40.0))
    with pytest.raises(reader.UnreadableNotice, match="too blurry, or not in English"):
        reader.read_pdf(picture_pdf())
    assert len(sizes) == 1


def test_clear_messages_without_tesseract_and_for_long_scans(monkeypatch):
    monkeypatch.setattr(scan.shutil, "which", lambda name: None)
    with pytest.raises(reader.UnreadableNotice, match="not set up"):
        reader.read_pdf(picture_pdf())
    with pytest.raises(reader.UnreadableNotice, match="5 pages or fewer"):
        reader.read_pdf(picture_pdf(6))


def test_a_tilted_page_is_straightened():
    page = Image.new("L", (800, 1000), 255)
    for y in range(100, 900, 40):
        ImageDraw.Draw(page).rectangle((80, y, 720, y + 12), fill=0)
    tilted = page.rotate(4, expand=True, fillcolor=255)
    fixed = scan._straighten(tilted)
    # Straight again: some rows are nearly white, and some are mostly black.
    rows = fixed.crop((150, 150, fixed.width - 150, fixed.height - 150))
    rows = rows.resize((1, rows.height), Image.BOX).tobytes()
    assert min(rows) < 30 and max(rows) > 225


@pytest.mark.parametrize(
    "field,value,quote",
    [
        ("min_cgpa", 7.0, "Minimum CGPA: 7.5"),
        ("deadline", "2027-01-10T17:00:00+05:30", "Submit by 40 January, 5:00 PM."),
        ("reporting_time", "10:00", "Reporting time: 9:30 AM"),
    ],
)
def test_a_value_that_is_not_in_its_line_is_not_trusted(field, value, quote):
    found = reader.check_field(field, {"value": value, "quote": quote, "vague": False}, reader.Notice([quote]))
    assert found["vague"] and found["value"] is None


@pytest.mark.parametrize("time,quote", [("17:00", "at 5 PM"), ("09:30", "at 09:30 hrs"), ("09:30", "at 0930 hrs"), ("00:30", "at 12:30 AM"), ("12:15", "at 12:15 PM")])
def test_the_usual_ways_to_write_a_time_are_accepted(time, quote):
    assert reader.check_field("reporting_time", {"value": time, "quote": quote, "vague": False}, reader.Notice([quote]))["value"] == time


def test_the_notice_date_must_be_clear():
    text = "Date: 5 January 2022"
    assert reader._date_is_in(reader.Notice([text]), date(2022, 1, 5))
    assert reader._date_is_in(reader.Notice(["Dated 05/01/27"]), date(2027, 1, 5))
    assert not reader._date_is_in(reader.Notice([text]), date(2027, 1, 5))
    assert not reader._date_is_in(reader.Notice([text], {1: [(16, 20)]}), date(2022, 1, 5))
