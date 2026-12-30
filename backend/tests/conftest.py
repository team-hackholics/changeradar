import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Empty settings win over .env, so tests never touch the real database or the real AI.
for name in ("SUPABASE_URL", "SUPABASE_SECRET_KEY", "GEMINI_API_KEY", "GROQ_API_KEY"):
    os.environ[name] = ""


@pytest.fixture(autouse=True)
def separate_data(tmp_path, monkeypatch):
    import ai
    import store

    monkeypatch.setattr(store, "DATA", tmp_path / "data")
    monkeypatch.setattr(ai, "CACHE", tmp_path / "ai_cache")
