import pymupdf
import pytest

import ai
import reader

PAGES = reader.Notice(["Open to: Computer, IT\nMinimum CGPA: 7.0\nApplicants must submit a resume by\n14 January, 5:00 PM.\nReport in the morning"])


def field(value, quote, vague=False):
    return {"value": value, "quote": quote, "vague": vague, "page": 9}


def test_quote_is_found_across_line_breaks_and_page_is_corrected():
    got = reader.check_field("documents", field(["Resume"], "Applicants must submit a resume by 14 January, 5:00 PM."), PAGES)
    assert got == {"value": ["resume"], "page": 1, "quote": "Applicants must submit a resume by 14 January, 5:00 PM.", "vague": False}


def test_invented_quote_is_vague():
    got = reader.check_field("min_cgpa", field(8.0, "Minimum CGPA: 8.0"), PAGES)
    assert got["vague"] and got["value"] is None and got["page"] is None


def test_guessed_time_is_thrown_away():
    got = reader.check_field("reporting_time", field("09:00", "Report in the morning"), PAGES)
    assert got["vague"] and got["value"] is None


@pytest.mark.parametrize("name,value", [("min_cgpa", 75), ("reporting_time", "9 AM"), ("branches", "Computer"), ("deadline", "soon")])
def test_wrong_shapes_are_vague(name, value):
    assert reader.check_field(name, field(value, "Minimum CGPA: 7.0"), PAGES)["vague"]


def test_missing_field_stays_missing():
    assert reader.check_field("deadline", None, PAGES) is None
    assert reader.check_field("deadline", field(None, "", vague=True), PAGES) is None


def test_reads_pdf_and_rejects_other_files():
    document = pymupdf.open()
    document.new_page().insert_text((72, 72), "Open to: Computer, IT")
    assert "Open to: Computer, IT" in reader.read_pdf(document.tobytes()).pages[0]
    with pytest.raises(reader.UnreadableNotice):
        reader.read_pdf(b"not a pdf")
    with pytest.raises(reader.UnreadableNotice, match="not a PDF"):
        reader.read_pdf(b"# Notes\n\nOpen to: Computer, IT\n")
    empty = pymupdf.open()
    empty.new_page()
    with pytest.raises(reader.UnreadableNotice):
        reader.read_pdf(empty.tobytes())


def test_backup_is_used_and_answer_is_saved(tmp_path, monkeypatch):
    calls = []

    def broken(prompt):
        calls.append("first")
        raise RuntimeError("limit reached")

    def working(prompt):
        calls.append("second")
        return '{"ok": true}'

    monkeypatch.setattr(ai, "CACHE", tmp_path)
    monkeypatch.setattr(ai, "PROVIDERS", [("gemini", broken), ("groq", working)])
    assert ai.ask_json("hello")["_provider"] == "groq"
    assert ai.ask_json("hello")["ok"] is True
    assert calls == ["first", "second"]


def test_both_failing_raises(tmp_path, monkeypatch):
    def broken(prompt):
        return "not json"

    monkeypatch.setattr(ai, "CACHE", tmp_path)
    monkeypatch.setattr(ai, "PROVIDERS", [("gemini", broken), ("groq", broken)])
    with pytest.raises(ai.AIError):
        ai.ask_json("hello")


def _pdf_with(text):
    document = pymupdf.open()
    document.new_page().insert_text((40, 60), text, fontsize=9)
    return document.tobytes()


def test_a_list_of_students_is_never_sent_to_the_ai():
    rows = [f"{number}\n{12210050 + number}\nStudent {number}" for number in range(12)]
    with pytest.raises(reader.UnreadableNotice, match="list of students"):
        reader.read_pdf(_pdf_with("Have not applied yet\nSr. No\nPRN NO.\nName\n" + "\n".join(rows)))
    # Some phone numbers, or many subject codes, are fine.
    phones = "Names of the coordinators\n" + "\n".join(f"98200000{number}" for number in range(10, 16))
    codes = "Name of the subject\n" + "\n".join(f"BCS{300 + number}  18-01-2027  9:30 AM" for number in range(30))
    for text in (phones, codes):
        assert reader.read_pdf(_pdf_with(text)).pages
