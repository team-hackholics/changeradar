import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Empty settings win over .env, so tests never touch the real database or the real AI.
for name in ("LOGIN_SECRET", "SUPABASE_URL", "SUPABASE_SECRET_KEY", "GEMINI_API_KEY", "GROQ_API_KEY", "NOTICE_PAGE", "BREVO_API_KEY", "EMAIL_FROM", "STUDENT_EMAILS"):
    os.environ[name] = ""


@pytest.fixture(autouse=True)
def separate_data(tmp_path, monkeypatch):
    import ai
    import store

    monkeypatch.setattr(store, "DATA", tmp_path / "data")
    monkeypatch.setattr(ai, "CACHE", tmp_path / "ai_cache")


@pytest.fixture(autouse=True)
def without_login(request, monkeypatch):
    """Most tests are not about the login, so they may call everything. test_auth.py uses the real check."""
    import auth
    import main

    if request.module.__name__ != "test_auth":
        monkeypatch.setitem(main.app.dependency_overrides, auth.check, lambda: None)
