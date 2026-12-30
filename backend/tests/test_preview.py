import copy

import pytest
from test_upload import SAMPLE, client, fake_ai, fields, notice, pdf  # noqa: F401

import ai
import store


def send(old=None, new=None, **data):
    files = {"new_file": ("new.pdf", new, "application/pdf")}
    if old:
        files["old_file"] = ("old.pdf", old, "application/pdf")
    return client.post("/api/revisions", files=files, data=data)


@pytest.fixture
def first(fake_ai):  # noqa: F811
    return send(notice("old"), notice("new")).json()


def approve_all(revision):
    for change in revision["changes"]:
        change["status"] = "approved"
    return store.save(revision)


def third_version(monkeypatch, **changed):
    """The AI now reads a third notice: the second one, with some fields replaced."""
    read = copy.deepcopy(fields("new"))
    read.update(changed)
    lines = [f["quote"] for f in read.values() if f]
    monkeypatch.setattr(ai, "ask_json", lambda *a, **k: {"notice_type": "placement", "notice_date": "2027-01-07", "title": "Campus placement drive", "fields": read})
    return pdf("Campus placement drive", "2027-01-07", *lines)


LATER = {"value": "2027-01-12T17:00:00+05:30", "quote": "Submit by 12 January, 5:00 PM.", "vague": False}
TEN = {"value": "10:00", "quote": "Reporting time: 10:00 AM", "vague": False}


def test_a_draft_shows_its_effect_but_is_not_published(fake_ai):  # noqa: F811
    draft = send(notice("old"), notice("new"), draft="true").json()
    assert draft["status"] == "draft"
    assert draft["outcomes"] == SAMPLE["outcomes"]


def test_publishing_only_changes_the_status_and_the_log(fake_ai):  # noqa: F811
    draft = send(notice("old"), notice("new"), draft="true").json()
    published = client.post(f"/api/revisions/{draft['id']}/publish").json()
    # The status, and one new line in the activity log.
    assert published["log"][:-1] == draft["log"] and published["log"][-1]["what"] == "Published the notice"
    assert published == {**draft, "status": "published", "log": published["log"]}
    assert client.post(f"/api/revisions/{draft['id']}/publish").json() == published
    assert store.load(draft["id"]) == published


def test_publishing_an_unknown_notice_is_404():
    assert client.post("/api/revisions/rev99/publish").status_code == 404


def test_a_third_version_is_compared_with_the_second(first, monkeypatch):
    third = send(new=third_version(monkeypatch, deadline=LATER), previous_revision_id="rev1", draft="true").json()
    assert (third["id"], third["previous_revision_id"], third["status"]) == ("rev2", "rev1", "draft")
    assert third["old_notice"] == first["new_notice"]
    deadline = third["changes"][0]
    assert deadline["old"]["value"].startswith("2027-01-10") and deadline["new"]["value"].startswith("2027-01-12")
    # The reporting time was never answered, so it is asked about again.
    assert [c["field"] for c in third["changes"]] == ["deadline", "reporting_time"]
    assert store.load("rev1") == first  # A draft never touches the earlier version.


def test_the_office_answer_is_remembered_for_the_third_version(first, monkeypatch):
    next(c for c in first["changes"] if c["field"] == "reporting_time")["resolved_value"] = "10:00"
    approve_all(first)
    third = send(new=third_version(monkeypatch, reporting_time=TEN), previous_revision_id="rev1").json()
    assert third["changes"] == [] and third["unchanged"]["reporting_time"] == "10:00"


def test_a_third_version_waits_until_the_second_is_approved(first, monkeypatch):
    data = third_version(monkeypatch, deadline=LATER)
    direct = send(new=data, previous_revision_id="rev1")
    assert direct.status_code == 409 and "approve every change" in direct.json()["detail"]
    assert send(new=data, previous_revision_id="rev1", draft="true").json()["id"] == "rev2"
    assert client.post("/api/revisions/rev2/publish").status_code == 409
    assert store.load("rev2")["status"] == "draft"
    first["changes"][0]["status"] = "approved"  # One of five is not enough.
    store.save(first)
    assert client.post("/api/revisions/rev2/publish").status_code == 409
    approve_all(first)
    assert client.post("/api/revisions/rev2/publish").json()["status"] == "published"


def test_the_same_third_version_opens_the_saved_one(first, monkeypatch):
    approve_all(first)
    data = third_version(monkeypatch, deadline=LATER)
    assert send(new=data, previous_revision_id="rev1").json()["id"] == "rev2"
    assert send(new=data, previous_revision_id="rev1").json()["id"] == "rev2"


def test_clear_messages_when_a_third_version_cannot_be_added(fake_ai):  # noqa: F811
    # Nothing uploaded yet, so rev1 is the sample.
    assert "sample" in send(new=notice("new"), previous_revision_id="rev1").json()["detail"]
    assert send(new=notice("new"), previous_revision_id="rev9").status_code == 404
    assert send(new=notice("new")).status_code == 400
    assert send(notice("old"), notice("new"), previous_revision_id="rev1").status_code == 400
    draft = send(notice("old"), notice("new"), draft="true").json()
    answer = send(new=notice("new"), previous_revision_id=draft["id"])
    assert answer.status_code == 400 and "Publish the earlier version" in answer.json()["detail"]


def test_student_list_has_only_names():
    assert client.get("/api/students").json()[0] == {"id": "asha", "name": "Asha"}
