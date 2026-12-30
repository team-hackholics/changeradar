"""Reads a scanned page with Tesseract, and says which words it is not sure about.

A misread number is the biggest risk, because 7.5 read as 1.5 still looks fine. So we straighten
the page, read it twice at different sizes, and doubt every number that the two readings disagree on.
"""

import os
import re
import shutil
from threading import Lock

import pymupdf
import pytesseract
from PIL import Image

SIZES = (3500, 2400)  # Height or width in pixels, whichever is longer. A4 at about 300 and 200 dpi.
SURE = 60  # Tesseract's own score, from 0 to 100.
SURE_NUMBER = 85
READABLE = 65  # The average score of a page we can use. A good photocopy gets about 90.
SECONDS = 120  # For one reading. The free server is slow.

# Tesseract starts one thread for each processor it sees. The free server only gives us a small part
# of one, so the threads would only slow each other down.
os.environ.setdefault("OMP_THREAD_LIMIT", "1")

# One at a time, because the free server has little memory.
_one_at_a_time = Lock()


class ScanProblem(Exception):
    """The office can fix this, usually with a better scan."""


def read_page(page: pymupdf.Page) -> tuple[str, list[tuple[int, int]]]:
    """Return the text, and where the doubtful words start and end once the text is on one line."""
    command = os.getenv("TESSERACT_CMD") or "tesseract"
    if shutil.which(command) is None:
        raise ScanProblem("This PDF is a scan, and reading scans is not set up on this server.")
    pytesseract.pytesseract.tesseract_cmd = command

    with _one_at_a_time:
        image = _straighten(_picture(page))
        try:
            words = _read(image)
            if not words or sum(score for _, score, _ in words) / len(words) < READABLE:
                raise ScanProblem("We could not read this scan safely. It may be too blurry, or not in English.")
            second = _read(image.resize([round(side * SIZES[1] / SIZES[0]) for side in image.size]))
        except RuntimeError as error:  # Tesseract took too long.
            raise ScanProblem("This scan took too long to read. Please try a smaller or clearer one.") from error
        except pytesseract.TesseractError as error:
            raise ScanProblem("This scan could not be read. Please scan it again.") from error

    agreed = {number for word, _, _ in second for number in _numbers(word)}
    text, doubtful, position, last_line = "", [], 0, None
    for word, score, line in words:
        if last_line is not None:
            text += " " if line == last_line else "\n"
            position += 1
        numbers = _numbers(word)
        if score < (SURE_NUMBER if numbers else SURE) or not agreed.issuperset(numbers):
            doubtful.append((position, position + len(word)))
        text += word
        position += len(word)
        last_line = line
    return text, doubtful


def _numbers(word: str) -> list[str]:
    return re.findall(r"\d+(?:[.:]\d+)*", word)


def _picture(page: pymupdf.Page) -> Image.Image:
    zoom = SIZES[0] / max(page.rect.width, page.rect.height)
    pixels = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY)
    return Image.frombytes("L", (pixels.width, pixels.height), pixels.samples)


def _straighten(image: Image.Image) -> Image.Image:
    """Find the tilt that gives the clearest rows. Lines of text and the gaps between them stand out then."""
    small = image.copy()
    small.thumbnail((700, 700))

    def clearness(angle: float) -> float:
        turned = small.rotate(angle, fillcolor=255, resample=Image.BILINEAR)
        rows = turned.resize((1, turned.height), Image.BOX).tobytes()  # One average shade for each row.
        return sum((a - b) ** 2 for a, b in zip(rows, rows[1:]))

    best = max((step / 2 for step in range(-16, 17)), key=clearness)  # -8 to 8 degrees
    return image.rotate(best, expand=True, fillcolor=255, resample=Image.BICUBIC) if best else image


def _read(image: Image.Image) -> list[tuple[str, float, tuple]]:
    """Every word, with its score and its line. --psm 1 also turns a page that is sideways or upside down."""
    found = pytesseract.image_to_data(
        image, config="--psm 1", output_type=pytesseract.Output.DICT, timeout=SECONDS
    )
    lines = zip(found["block_num"], found["par_num"], found["line_num"])
    return [
        (word, float(score), line)
        for text, score, line in zip(found["text"], found["conf"], lines)
        for word in text.split()
    ]
