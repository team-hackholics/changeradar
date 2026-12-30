"""The made-up college notice page that the agent watches in the demo.

A real college would set NOTICE_PAGE to its own page instead. In the demo, the office can put out a revised
exam notice, so everyone can see the agent find it.
"""

import html

from fastapi import APIRouter, HTTPException, Response

import sample
import store

NAME = "Sample College notice page"
PATH = "/notice-page"
FIRST = {"notice_v1.pdf": "Campus placement drive", "scholarship_v1.pdf": "Merit scholarship 2027", "exam_v1.pdf": "Semester exam"}
OLD, NEW = "exam_v1.pdf", "exam_v2.pdf"

router = APIRouter()
_added: dict[str, str] = {}  # A restart takes the page back to its first three notices.


def put_out_revised() -> None:
    """Add the revised exam notice. What we made from it earlier is archived, so it can be found again."""
    with store.lock:
        sample.put_away(read(OLD), read(NEW))
        _added[NEW] = "Semester exam (revised)"


def read(name: str) -> bytes:
    return (store.SAMPLES / name).read_bytes()


@router.get(PATH)
def page() -> Response:
    links = [
        f'<li><a href="{PATH}/{name}">{html.escape(title)}</a></li>' for name, title in reversed((FIRST | _added).items())
    ]
    return Response(PAGE.replace("LINKS", "\n".join(links)), media_type="text/html")


@router.get(PATH + "/{name}")
def notice(name: str) -> Response:
    if name not in FIRST | _added:
        raise HTTPException(404, "We could not find that notice.")
    return Response(read(name), media_type="application/pdf")


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sample College of Engineering: notices</title>
<style>
body { max-width: 640px; margin: 0 auto; padding: 40px 20px; background: #f7f4ec; color: #26221a; font: 1.0625rem/1.6 Georgia, serif; }
h1 { margin: 0; font-size: 1.75rem; line-height: 1.25; }
ul { padding: 0; list-style: none; }
li { border-top: 1px solid #d8cfbb; }
a { display: block; padding: 14px 0; color: #7a2e1d; }
small { color: #665f50; }
</style>
</head>
<body>
<h1>Sample College of Engineering</h1>
<p>Notices, newest first</p>
<ul>
LINKS
</ul>
<small>Made-up page for the ChangeRadar demo. This is not a real college.</small>
</body>
</html>
"""
