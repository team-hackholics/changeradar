"""Starts the ChangeRadar backend."""

import json
import logging
import os
import shutil
import threading
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

from fastapi import Depends, FastAPI, Form, HTTPException, Request, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import Response  # noqa: E402
from pydantic import BaseModel  # noqa: E402

import ai  # noqa: E402
import ask  # noqa: E402
import auth  # noqa: E402
import home as home_pages  # noqa: E402
import messages  # noqa: E402
import noticeboard  # noqa: E402
import languages  # noqa: E402
import office_routes  # noqa: E402
import preview  # noqa: E402
import progress  # noqa: E402
import reminders  # noqa: E402
import sample  # noqa: E402
import store  # noqa: E402
import upload  # noqa: E402
import watch  # noqa: E402


@asynccontextmanager
async def _start(_: FastAPI):
    """The agent watches the notice page and the deadlines, and sends emails, for as long as the app runs."""
    threading.Thread(target=watch.run_forever, daemon=True).start()
    threading.Thread(target=reminders.run_forever, daemon=True).start()
    threading.Thread(target=messages.run_forever, daemon=True).start()
    yield


# auth.check runs before every call, also before the ones in office_routes.py.
app = FastAPI(title="ChangeRadar", lifespan=_start, dependencies=[Depends(auth.check)])

# Websites that may call this backend. On Render, set FRONTEND_URLS to the Vercel link.
# Use commas between links if there is more than one.
allowed = ["http://localhost:5173"]
allowed += [url.strip().rstrip("/") for url in os.getenv("FRONTEND_URLS", "").split(",") if url.strip()]
app.add_middleware(CORSMiddleware, allow_origins=allowed, allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def _tell_the_emails(request, call_next):
    """After a click that may have saved something, look at once if a student must get an email."""
    response = await call_next(request)
    if request.method == "POST" and response.status_code < 400:
        messages.wake()
    return response


app.include_router(auth.router)
app.include_router(office_routes.router)
app.include_router(noticeboard.router)


@app.middleware("http")
async def translate_for_student(request: Request, call_next):
    """A student's page asks for Hindi ("hi") or Marathi ("mr"). The saved notice stays in English."""
    response = await call_next(request)
    language = request.headers.get("accept-language")
    if language not in languages.LANGUAGES or not response.headers.get("content-type", "").startswith("application/json"):
        return response
    answer = json.loads(b"".join([part async for part in response.body_iterator]))
    text = json.dumps(languages.translate_answer(answer, language), ensure_ascii=False)
    # The other headers stay, because they allow the website to read the answer.
    kept = {name: value for name, value in response.headers.items() if name != "content-length"}
    return Response(text.encode(), response.status_code, kept)


MAX_FILE = 10 * 1024 * 1024
log = logging.getLogger("changeradar")

SETTINGS = ["SUPABASE_URL", "SUPABASE_SECRET_KEY", "GEMINI_API_KEY", "GROQ_API_KEY"]


@app.get("/")
def home():
    return {"app": "ChangeRadar", "status": "running"}


@app.get("/api/health")
def health():
    """Shows what is set up. It says which settings are missing, never their values."""
    return {
        "status": "ok",
        "missing_settings": [name for name in SETTINGS if not os.getenv(name)],
        "tesseract": shutil.which(os.getenv("TESSERACT_CMD") or "tesseract") is not None,
    }


@app.get("/api/revisions/{revision_id}")
def get_revision(revision_id: str):
    try:
        return store.load(revision_id)
    except KeyError:
        raise HTTPException(404, "We could not find that notice.")


@app.get("/api/revisions/{revision_id}/progress")
def get_progress(revision_id: str):
    try:
        return progress.progress(revision_id)
    except KeyError:
        raise HTTPException(404, "We could not find that notice.")


@app.post("/api/revisions/{revision_id}/reminders")
def run_reminders(revision_id: str):
    try:
        return reminders.run(revision_id)
    except KeyError:
        raise HTTPException(404, "We could not find that notice.")


@app.get("/api/students")
def students():
    """Names for the pages. The marks and submitted documents stay in the backend."""
    return [{"id": student["id"], "name": student["name"]} for student in store.load_students()]


@app.get("/api/home")
def office_home():
    """What the agent did with each notice, and what it needs from the office."""
    return home_pages.office()


@app.post("/api/watch/check")
def check_notice_page():
    """Look at the notice page now, instead of at the next minute."""
    watch.check()
    return watch.status()


@app.post("/api/watch/demo")
def put_out_revised_notice():
    """Only for our made-up notice page: add a revised notice, so everyone can see the agent find it."""
    if not watch.status()["demo"]:
        raise HTTPException(409, "The agent is watching a real notice page now.")
    noticeboard.put_out_revised()
    return watch.status()


@app.get("/api/students/{student_id}/home")
def student_home(student_id: str):
    """One student's own details, tasks and approved changes."""
    try:
        return home_pages.student(student_id)
    except KeyError:
        raise HTTPException(404, "We could not find that student.")


class Question(BaseModel):
    question: str


@app.post("/api/students/{student_id}/ask")
def ask_question(student_id: str, body: Question):
    """Look up the answer to a student's question in their own approved notices."""
    try:
        return ask.answer(student_id, body.question)
    except KeyError:
        raise HTTPException(404, "We could not find that student.")
    except ask.BadQuestion as error:
        raise HTTPException(400, str(error))


@app.get("/api/students/{student_id}/notices")
def own_notices(student_id: str):
    _check_student(student_id)
    return upload.own_revisions(student_id)


@app.post("/api/students/{student_id}/notices")
def upload_own_notices(student_id: str, old_file: UploadFile, new_file: UploadFile):
    """A student uploads two notices for themselves. Nobody else gets anything from it."""
    _check_student(student_id)
    old_name, new_name = old_file.filename or "old.pdf", new_file.filename or "new.pdf"
    try:
        return upload.make_own_revision(student_id, old_name, read_upload(old_file), new_name, read_upload(new_file))
    except upload.AlreadyPublished as error:
        raise HTTPException(409, str(error))
    except upload.BadNotice as error:
        raise HTTPException(400, str(error))
    except ai.AIError as error:
        raise _ai_problem(error)


def _check_student(student_id: str) -> None:
    if student_id not in {student["id"] for student in store.load_students()}:
        raise HTTPException(404, "We could not find that student.")


def _ai_problem(error: Exception) -> HTTPException:
    log.warning("AI could not read a notice: %s", error)
    return HTTPException(503, "The AI could not read the notices just now. Please try again in a minute.")


def read_upload(file: UploadFile) -> bytes:
    data = file.file.read(MAX_FILE + 1)
    if len(data) > MAX_FILE:
        raise HTTPException(413, "Each file must be 10 MB or smaller.")
    return data


@app.post("/api/revisions")
def upload_notices(
    new_file: UploadFile,
    old_file: UploadFile | None = None,
    previous_revision_id: Annotated[str | None, Form()] = None,
    draft: Annotated[bool, Form()] = False,
):
    """Send `old_file` to compare two notices, or `previous_revision_id` for a newer version."""
    if (old_file is None) == (not previous_revision_id):
        raise HTTPException(400, "Send either the old notice or the id of the earlier version.")
    new_name, new_data = new_file.filename or "new.pdf", read_upload(new_file)
    try:
        if previous_revision_id:
            return upload.make_next_revision(previous_revision_id, new_name, new_data, draft)
        return upload.make_revision(old_file.filename or "old.pdf", read_upload(old_file), new_name, new_data, draft)
    except KeyError:
        raise HTTPException(404, "We could not find the earlier version.")
    except upload.BadNotice as error:
        raise HTTPException(400, str(error))
    except preview.CannotPublish as error:
        raise HTTPException(409, str(error))
    except ai.AIError as error:
        raise _ai_problem(error)


@app.post("/api/sample")
def start_sample():
    """Open our two sample notices as a new draft, so everyone can try the app from the start."""
    try:
        return sample.start()
    except (ai.AIError, upload.BadNotice) as error:  # Our own files are fine, so the AI misread them.
        raise _ai_problem(error)


@app.post("/api/revisions/{revision_id}/publish")
def publish(revision_id: str):
    try:
        return preview.publish(revision_id)
    except KeyError:
        raise HTTPException(404, "We could not find that notice.")
    except preview.CannotPublish as error:
        raise HTTPException(409, str(error))
