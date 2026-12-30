"""Looks at a notice page again and again, and compares a revised notice with its earlier version, without a click.

What it finds is always a draft. The office still publishes it and approves every change.
It never guesses which two notices belong together: the type, the title and, for an exam, the subject must match,
and the dates must say which one is newer. If not, it tells the office.
"""

import logging
import os
import re
import threading
import time
from collections.abc import Callable
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import unquote, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

import ai
import noticeboard
import preview
import progress
import store
import upload

MOST = 10  # PDFs from one page. The newest are at the top on most notice pages.
MAX_FILE = 10 * 1024 * 1024
MOST_KEPT = 2 * 1024 * 1024  # A larger file is downloaded again at each check, to save memory.
MOST_NOTES = 3  # A real page has many files that are not for us. The office does not need a line for each one.
NAME = "ChangeRadar"  # How we introduce ourselves to a website.
FIRST_CHECK = 5  # Seconds after the start, so the app answers quickly first.
EXTRA_WORDS = r"\b(re-?vised|updated?|new|corrected|first|second|third|notices?|revision|version|corrigendum)\b|[^a-z0-9]+"

# Files on a college website that are never a notice we can use. Some are lists of students, which are private.
NOT_NOTICES = re.compile(
    r"\b(regulations?|rules|brochure|prospectus|fees? structure|disclosures?|manual|academic calendar|syllabus|curriculum|recruitment|vacanc(y|ies)"
    r"|faculty|staff|tender|quotations?|advertisement|advt|balance sheet|audit|application forms?|results?|rank|merit list|selection list"
    r"|selected|shortlisted|allot(ted|ment)|(list of|provisional|final) students?|students? list)\b"
)

log = logging.getLogger("changeradar")
_checking = threading.Lock()  # Two checks at the same time would do the same work twice.
_readings: dict[str, dict] = {}  # By the fingerprint of the file, so the AI reads each file once.
_refused: dict[str, str] = {}  # Files that we cannot read, and why.
_downloads: dict[str, tuple[dict, bytes]] = {}  # By address, so a file that did not change is not downloaded again.
_last = {"checked_at": None, "files": 0, "notes": []}


class PageProblem(Exception):
    """The message says what is wrong with the notice page."""


def every_minutes() -> int:
    """A real page is somebody else's server, so we ask it less often."""
    return 15 if _page_url() else 1


def _page_url() -> str:
    return os.getenv("NOTICE_PAGE", "").strip()


def run_forever() -> None:
    time.sleep(FIRST_CHECK)
    while True:
        try:
            check()
        except Exception:  # One bad check must not stop the next one.
            log.exception("The notice page check failed")
        time.sleep(every_minutes() * 60)


def status(everything: list[dict] | None = None) -> dict:
    """For the office's home page. `found` is what the agent started by itself, newest first."""
    url = _page_url()
    found = [item for item in everything or store.load_all() if item.get("found_on_page") and item["status"] != "archived"]
    found.sort(key=lambda item: int(item["id"].removeprefix("rev")), reverse=True)
    return {
        "name": urlsplit(url).netloc if url else noticeboard.NAME,
        "url": url or noticeboard.PATH,
        "demo": not url,
        "every_minutes": every_minutes(),
        **_last,
        "found": [
            {"id": item["id"], "title": item["title"], "file_name": item["new_notice"]["file_name"], "at": item["log"][0]["at"]}
            for item in found[:3]
        ],
    }


def check() -> None:
    """Look at the page once."""
    with _checking:
        notes, files = [], []
        try:
            files = _fetch()
        except PageProblem as error:
            notes.append(str(error))
        known = _group(files, notes)
        for notices in known.values():
            try:
                _compare_newest(notices, notes)
            except (upload.BadNotice, preview.CannotPublish) as error:
                notes.append(f"{notices[-1]['name']}: {error}")
            except ai.AIError:
                notes.append(f"{notices[-1]['name']}: the AI was busy. The agent tries again at the next check.")
        _last.update(checked_at=datetime.now(progress.INDIA).isoformat(timespec="seconds"), files=len(files), notes=notes)


def _group(files: list[tuple[str, bytes]], notes: list[str]) -> dict[tuple, list[dict]]:
    """The versions of each notice, oldest first."""
    groups: dict[tuple, dict[str, dict]] = {}
    left_out = []
    for name, data in files:
        key = upload.fingerprint(data)
        if key not in _readings and key not in _refused:
            try:
                _readings[key] = upload.read_notice("new", data)
            except upload.BadNotice as error:
                _refused[key] = str(error).removeprefix("The new notice: ")
            except ai.AIError:
                notes.append(f"{name}: the AI was busy. The agent tries again at the next check.")
                continue
        if key in _refused:
            left_out.append(f"{name}: {_refused[key]}")
            continue
        found = _readings[key]
        groups.setdefault(_same(found["notice_type"], found["title"], found["fields"]), {})[key] = {
            "name": name,
            "data": data,
            "found": found,
        }
    if len(left_out) > MOST_NOTES:
        left_out = [f"{len(left_out)} files on the page are not notices that we can use. For example, {left_out[0]}"]
    notes += left_out
    return {key: sorted(versions.values(), key=lambda item: item["found"]["notice_date"]) for key, versions in groups.items()}


def _same(notice_type: str, title: str | None, fields: dict) -> tuple:
    """Two notices with the same key are versions of one notice."""
    subject = (fields.get("subject") or {}).get("value") if notice_type == "exam" else None
    return (notice_type, re.sub(EXTRA_WORDS, " ", (title or "").lower()).strip(), str(subject or "").lower())


def _compare_newest(notices: list[dict], notes: list[str]) -> None:
    newest = notices[-1]
    found = newest["found"]
    saved = _newest_saved(_same(found["notice_type"], found["title"], found["fields"]))
    if saved:
        if found["file"] == saved.get("new_file") or found["notice_date"] <= saved["new_notice"]["notice_date"]:
            return  # We already have it, or something newer.
        upload.make_next_revision(saved["id"], newest["name"], newest["data"], draft=True, found_on_page=True)
    elif len(notices) > 1:
        before = notices[-2]
        if before["found"]["notice_date"] == found["notice_date"]:
            notes.append(f"{before['name']} and {newest['name']} have the same date, so the agent cannot tell which one is newer.")
            return
        upload.save_pair(before["name"], before["found"], newest["name"], found)


def _newest_saved(key: tuple) -> dict | None:
    """The office's latest version of this notice."""
    versions = [
        item
        for item in store.load_all()
        if item["status"] != "archived"
        and not item.get("owner")
        and _same(item.get("notice_type", "placement"), item["title"], item.get("fields") or {}) == key
    ]
    return max(versions, key=lambda item: item["new_notice"]["notice_date"], default=None)


# Getting the page and its files


def _fetch() -> list[tuple[str, bytes]]:
    """The name and content of each PDF on the page."""
    if url := _page_url():
        with httpx.Client(timeout=20, follow_redirects=True, headers={"User-Agent": NAME}) as client:
            return _read_page(client, url)
    # Our own page is inside this app, so it is read directly instead of over the internet.
    names = [link.rsplit("/", 1)[1] for link in _pdf_links(noticeboard.PATH, noticeboard.page().body.decode())]
    return [(name, noticeboard.read(name)) for name in names]


def _read_page(client: httpx.Client, url: str) -> list[tuple[str, bytes]]:
    try:
        allowed = _visitor_rules(client, url)
        if not allowed(url):
            raise PageProblem("This website does not allow automatic visitors on its notice page.")
        page, url = _download(client, url)  # The website can send us on, for example from http to https.
    except httpx.HTTPError as error:
        raise PageProblem("The notice page could not be opened.") from error
    files = []
    links = [link for link in _pdf_links(url, page.decode("utf-8", "replace")) if allowed(link)]
    for link in links:
        try:
            data, address = _download(client, link, _downloads.get(link))
            if not _same_site(address, url):
                raise PageProblem("The file is on another website.")
            files.append((unquote(urlsplit(link).path.rsplit("/", 1)[1])[-80:], data))
        except (httpx.HTTPError, PageProblem) as error:
            log.warning("A notice could not be downloaded: %s", type(error).__name__)
    for gone in set(_downloads) - set(links):
        del _downloads[gone]
    return files


def _visitor_rules(client: httpx.Client, url: str) -> Callable[[str], bool]:
    """What the website's robots.txt allows. A website without one allows everything."""
    rules = RobotFileParser()
    reply = client.get(urljoin(url, "/robots.txt"))
    rules.parse(reply.text.splitlines() if reply.status_code == 200 else [])
    return lambda address: rules.can_fetch(NAME, address)


def _download(client: httpx.Client, address: str, before: tuple[dict, bytes] | None = None) -> tuple[bytes, str]:
    """The content and its final address. With `before`, the website only sends the file if it changed."""
    data = b""
    with client.stream("GET", address, headers=before[0] if before else {}) as reply:
        if before and reply.status_code == 304:  # Not changed.
            return before[1], str(reply.url)
        reply.raise_for_status()
        for part in reply.iter_bytes():
            data += part
            if len(data) > MAX_FILE:
                raise PageProblem("The notice page or a file on it is too large.")
        marks = {"If-None-Match": reply.headers.get("etag"), "If-Modified-Since": reply.headers.get("last-modified")}
        marks = {name: value for name, value in marks.items() if value}
        if marks and len(data) <= MOST_KEPT and address.lower().split("?")[0].endswith(".pdf"):
            _downloads[address] = (marks, data)
        return data, str(reply.url)


class _Links(HTMLParser):
    """Every link, with its words, and if it is in a menu."""

    PARTS = ("nav", "header", "footer", "main", "article")

    def __init__(self):
        super().__init__()
        self.found: list[dict] = []
        self.inside: list[str] = []
        self.link = None

    def handle_starttag(self, tag, attrs):
        if tag in self.PARTS:
            self.inside.append(tag)
        if tag == "a" and (address := dict(attrs).get("href")):
            # An article can have a header of its own, with the link to the notice.
            header = "header" in self.inside and not {"main", "article"} & set(self.inside)
            self.link = {"address": address.strip(), "words": "", "menu": header or bool({"nav", "footer"} & set(self.inside))}
            self.found.append(self.link)

    def handle_data(self, data):
        if self.link:
            self.link["words"] += data

    def handle_endtag(self, tag):
        if tag == "a":
            self.link = None
        if tag in self.inside:  # Real pages often forget to close something, so close that too.
            del self.inside[len(self.inside) - 1 - self.inside[::-1].index(tag) :]


def _same_site(one: str, two: str) -> bool:
    """With or without "www." is the same website. A link from https back to http is not safe."""
    first, second = urlsplit(one), urlsplit(two)
    return first.netloc.removeprefix("www.") == second.netloc.removeprefix("www.") and first.scheme in (second.scheme, "https")


def _pdf_links(url: str, page: str) -> list[str]:
    """Only PDFs from the same website, so a link cannot send us anywhere else. Files from the menu come only if there is nothing else."""
    parser = _Links()
    parser.feed(page)
    links, menu = [], []
    for link in parser.found:
        try:
            full = urljoin(url, link["address"]).split("#")[0]
            path = urlsplit(full).path
            if not (_same_site(full, url) and path.lower().endswith(".pdf")):
                continue
        except ValueError:
            continue
        words = re.sub(r"[^a-z0-9]+", " ", f"{link['words']} {unquote(path.rsplit('/', 1)[-1][:-4])}".lower())
        if not NOT_NOTICES.search(words):
            (menu if link["menu"] else links).append(full)
    return list(dict.fromkeys(links or menu))[:MOST]
