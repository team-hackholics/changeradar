"""Turns the two sample notices into scans of different quality, and reads them with Tesseract and the real AI.

    python try_scans.py

A wrong value is always a failure. An unclear one is fine for a bad scan, because the office is asked.
"""

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

from try_reader import store  # also loads backend/.env

import pymupdf
from PIL import Image, ImageFilter

import reader

# name: (dots per inch, tilt in degrees, blur, noise, must every field be right?)
SCANS = {
    "clean": (200, 0, 0, 0, True),
    "tilted a little": (200, 2, 0, 0.1, True),
    "tilted a lot": (200, -5, 0, 0.1, True),
    "sideways": (200, 90, 0, 0, True),
    "upside down": (200, 180, 0, 0, True),
    "photocopy": (150, 1, 0.8, 0.25, False),
    "blurry": (120, 0, 1.2, 0.3, False),
    "very blurry": (100, 0, 1.8, 0.3, False),
}


def make_scan(data: bytes, dpi: int, tilt: float, blur: float, noise: float) -> bytes:
    """A PDF that holds only a picture of the first page."""
    pixels = pymupdf.open(stream=data, filetype="pdf")[0].get_pixmap(dpi=dpi, colorspace=pymupdf.csGRAY)
    image = Image.frombytes("L", (pixels.width, pixels.height), pixels.samples)
    image = image.rotate(tilt, expand=True, fillcolor=255, resample=Image.BICUBIC)
    image = image.filter(ImageFilter.GaussianBlur(blur))
    if noise:
        image = Image.blend(image, Image.effect_noise(image.size, 80), noise)
    picture = BytesIO()
    image.save(picture, "PNG")
    document = pymupdf.open()
    page = document.new_page(width=image.width * 72 / dpi, height=image.height * 72 / dpi)
    page.insert_image(page.rect, stream=picture.getvalue())
    return document.tobytes()


def main() -> int:
    sample = json.loads((store.SAMPLES / "revision.json").read_text(encoding="utf-8"))
    jobs = [(side, name) for name in SCANS for side in ("old", "new")]

    def check(job) -> tuple[bool, str]:
        side, name = job
        *quality, must_be_right = SCANS[name]
        original = (store.SAMPLES / f"notice_v{1 if side == 'old' else 2}.pdf").read_bytes()
        try:
            got = reader.extract(reader.read_pdf(make_scan(original, *quality)), use_cache=False)
        except reader.UnreadableNotice as error:
            return not must_be_right, f"refused: {error}"
        wrong, unclear = [], []
        if got["notice_date"] != sample[f"{side}_notice"]["notice_date"]:
            (wrong if got["notice_date"] else unclear).append(f"notice date {got['notice_date']}")
        for change in sample["changes"]:
            found, expected = got["fields"][change["field"]], change[side]["value"]
            value = found and found["value"]
            if value != expected:
                (wrong if value is not None else unclear).append(f"{change['field']} {value!r} from {found and found['quote']!r}")
        good = not wrong and not (must_be_right and unclear)
        return good, f"WRONG {wrong}, unclear {unclear}" if wrong or unclear else f"all right ({got['provider']})"

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(check, jobs))
    for (side, name), (good, message) in zip(jobs, results):
        print(f"{'ok  ' if good else 'FAIL'} {name}, {side} notice: {message}")
    bad = sum(not good for good, _ in results)
    print("PASSED" if not bad else f"{bad} of {len(jobs)} scans failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
