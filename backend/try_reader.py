"""Reads the two demo notices with the real AI, several times, and checks the fields.

    python try_reader.py old.pdf new.pdf      (your own PDFs)
    python try_reader.py                      (PDFs made from the sample lines)

Saved answers are turned off, so every run uses real AI calls.
"""

import json
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

import pymupdf  # noqa: E402

import ai  # noqa: E402
import reader  # noqa: E402
import store  # noqa: E402

RUNS = 3


def make_pdf(lines: list[str]) -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    # A narrow box, so long lines wrap the way they do in real notices.
    page.insert_textbox(pymupdf.Rect(72, 72, 330, 700), "\n".join(lines), fontsize=12)
    return document.tobytes()


def read(notice: reader.Notice) -> dict:
    """Always a new AI call. If both AIs are at their limit for this minute, wait and try again."""
    for _ in range(4):
        try:
            return reader.extract(notice, use_cache=False)
        except ai.AIError:
            time.sleep(20)
    return reader.extract(notice, use_cache=False)


def main() -> int:
    sample = json.loads((store.SAMPLES / "revision.json").read_text(encoding="utf-8"))
    notices = []
    for index, side in enumerate(["old", "new"]):
        if len(sys.argv) == 3:
            data = Path(sys.argv[index + 1]).read_bytes()
        else:
            lines = ["Campus placement drive", f"Date: {sample[side + '_notice']['notice_date']}"]
            lines += list(dict.fromkeys(change[side]["quote"] for change in sample["changes"]))
            data = make_pdf(lines)
        notices.append((side, reader.read_pdf(data)))

    wrong = 0
    for run in range(1, RUNS + 1):
        for side, pages in notices:
            got = read(pages)
            bad = []
            for change in sample["changes"]:
                found = got["fields"][change["field"]] or {}
                value = found.get("value")
                expected = change[side]["value"]
                if isinstance(value, list):
                    value, expected = sorted(value), sorted(expected)
                if value != expected or (expected is None and not found.get("vague")):
                    bad.append(f"{change['field']}: got {value!r}, expected {expected!r}, line {found.get('quote')!r}")
            wrong += len(bad)
            print(f"run {run} {side} ({got['provider']}, dated {got['notice_date']}): {'all 5 right' if not bad else bad}")
    print("PASSED" if not wrong else f"{wrong} wrong fields")
    return 1 if wrong else 0


if __name__ == "__main__":
    raise SystemExit(main())
