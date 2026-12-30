"""Starts the ChangeRadar backend."""

import logging
import os
import shutil
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

from fastapi import FastAPI, HTTPException, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

import ai  # noqa: E402
import office_routes  # noqa: E402
import store  # noqa: E402
import upload  # noqa: E402

app = FastAPI(title="ChangeRadar")

# Websites that may call this backend. On Render, set FRONTEND_URLS to the Vercel link.
# Use commas between links if there is more than one.
allowed = ["http://localhost:5173"]
allowed += [url.strip().rstrip("/") for url in os.getenv("FRONTEND_URLS", "").split(",") if url.strip()]
app.add_middleware(CORSMiddleware, allow_origins=allowed, allow_methods=["*"], allow_headers=["*"])

app.include_router(office_routes.router)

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


@app.post("/api/revisions")
def upload_notices(old_file: UploadFile, new_file: UploadFile):
    old_data, new_data = old_file.file.read(MAX_FILE + 1), new_file.file.read(MAX_FILE + 1)
    if max(len(old_data), len(new_data)) > MAX_FILE:
        raise HTTPException(413, "Each file must be 10 MB or smaller.")
    try:
        return upload.make_revision(old_file.filename or "old.pdf", old_data, new_file.filename or "new.pdf", new_data)
    except upload.BadNotice as error:
        raise HTTPException(400, str(error))
    except ai.AIError as error:
        log.warning("AI could not read a notice: %s", error)
        raise HTTPException(503, "The AI could not read the notices just now. Please try again in a minute.")
