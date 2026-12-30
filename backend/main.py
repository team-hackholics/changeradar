"""Starts the ChangeRadar backend."""

import os
import shutil
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent / ".env")

from fastapi import FastAPI, HTTPException  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

import office_routes  # noqa: E402
import store  # noqa: E402

app = FastAPI(title="ChangeRadar")

# Websites that may call this backend. On Render, set FRONTEND_URLS to the Vercel link.
# Use commas between links if there is more than one.
allowed = ["http://localhost:5173"]
allowed += [url.strip().rstrip("/") for url in os.getenv("FRONTEND_URLS", "").split(",") if url.strip()]
app.add_middleware(CORSMiddleware, allow_origins=allowed, allow_methods=["*"], allow_headers=["*"])

app.include_router(office_routes.router)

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
