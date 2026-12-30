import pytest
from fastapi.testclient import TestClient

import main
import store

client = TestClient(main.app)


@pytest.fixture(autouse=True)
def separate_data(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DATA", tmp_path / "data")


def test_returns_the_sample_revision():
    answer = client.get("/api/revisions/rev1")
    assert answer.status_code == 200
    assert answer.json()["title"] == "Campus placement drive"
    assert len(answer.json()["changes"]) == 5


def test_unknown_revision_is_404():
    assert client.get("/api/revisions/nothing").status_code == 404


def test_saved_revision_is_returned_instead_of_the_sample():
    revision = store.load("rev1")
    revision["title"] = "Changed “title”"
    store.save(revision)
    assert client.get("/api/revisions/rev1").json()["title"] == "Changed “title”"


def test_ids_cannot_reach_other_files():
    for bad in ("../samples/revision", "a/b", "", "a.b"):
        with pytest.raises(KeyError):
            store.load(bad)


def test_health_never_shows_a_key(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "very-secret-value")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    answer = client.get("/api/health")
    assert "very-secret-value" not in answer.text
    assert "GROQ_API_KEY" in answer.json()["missing_settings"]
    assert "GEMINI_API_KEY" not in answer.json()["missing_settings"]


def test_only_our_website_may_call_the_backend():
    ours = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    other = client.get("/api/health", headers={"Origin": "https://example.com"})
    assert ours.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "access-control-allow-origin" not in other.headers
