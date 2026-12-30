"""Emails to students. Nothing is really sent here."""

import json
from datetime import datetime, timedelta

import httpx
import pytest
from test_home import approve, call, finish, setup, upload  # noqa: F401  (setup is used by every test)
from test_third_version import LATER, next_version

import messages
import progress
import reminders
import store


@pytest.fixture(autouse=True)
def sent(monkeypatch):
    """What would have gone to Brevo."""
    monkeypatch.setenv("BREVO_API_KEY", "a-test-key")
    monkeypatch.setenv("EMAIL_FROM", "office@example.com")
    monkeypatch.setenv("STUDENT_EMAILS", "asha:asha@example.com, rohan:rohan@example.com, meera:meera@example.com, kabir:kabir@example.com")
    outbox, replies = [], []

    def post(url, json, headers, timeout):
        outbox.append(json)
        assert url == messages.API and headers["api-key"] == "a-test-key"
        reply = replies.pop(0) if replies else httpx.Response(201, json={"messageId": "1"})
        if isinstance(reply, Exception):
            raise reply
        return reply

    monkeypatch.setattr(messages.httpx, "post", post)
    outbox_and_replies = type("Sent", (), {"all": outbox, "replies": replies})()
    return outbox_and_replies


def round_(sent):
    """Who got an email this time, and about what."""
    before = len(sent.all)
    messages.send_all()
    return [(item["to"][0]["name"], item["subject"]) for item in sent.all[before:]]


def log():
    return [entry["what"] for entry in store.load("rev1")["log"] if entry["who"] == "ChangeRadar"]


NEW = "Campus placement drive: what changed for you"


def test_one_email_for_each_affected_student_after_everything_is_approved(sent):
    revision = upload()
    assert round_(sent) == []
    approve(revision, "c_deadline", "c_documents", "c_branches")
    assert round_(sent) == []  # Two changes are still open.
    finish(revision)
    assert round_(sent) == [("Asha", NEW), ("Rohan", NEW), ("Meera", NEW)]  # Kabir is not affected.
    assert round_(sent) == []
    assert log()[-1] == "Emailed Asha, Rohan and Meera about what changed for them"


def test_the_email_has_the_task_but_nothing_private(sent):
    finish(upload())
    messages.send_all()
    asha, rohan, _ = [item["htmlContent"] for item in sent.all]
    assert "Upload your semester 5 marksheet" in asha and "10 January, 5:00 PM" in asha and "From the notice" in asha
    assert "/student-tasks" in asha
    assert "You are no longer eligible" in rohan and "7.2" not in rohan
    assert sent.all[0]["to"] == [{"email": "asha@example.com", "name": "Asha"}]


def test_no_address_is_saved_or_shown(sent):
    finish(upload())
    messages.send_all()
    assert "@" not in json.dumps(store.load("rev1")["messages"])
    assert "example.com" not in json.dumps(call("GET", "home"))


def test_a_reminder_from_the_office_and_from_the_agent(sent):
    finish(upload())
    messages.send_all()
    reminders.run("rev1", "agent")
    first = [("Asha", "Reminder: Upload your semester 5 marksheet"), ("Meera", "Reminder: Apply for the placement drive")]
    assert round_(sent) == first
    assert round_(sent) == []
    reminders.run("rev1")
    assert round_(sent) == first


def test_a_finished_task_gets_no_reminder(sent):
    finish(upload())
    reminders.run("rev1")
    call("POST", "tasks/rev1:asha:c_documents/done")
    assert ("Asha", "Reminder: Upload your semester 5 marksheet") not in round_(sent)


def test_a_newer_version(sent):
    finish(upload())
    messages.send_all()
    second = next_version(store.load("rev1"), 2, deadline=LATER)
    approve(second)
    assert round_(sent) == [("Asha", NEW), ("Meera", NEW)]  # Rohan was already out.
    assert "12 January, 5:00 PM" in sent.all[-1]["htmlContent"]


def test_a_task_that_is_not_needed_any_more(sent):
    finish(upload())
    messages.send_all()
    second = next_version(store.load("rev1"), 2, documents=["resume"])
    approve(second)
    assert ("Asha", "Campus placement drive: you do not need to do this any more") in round_(sent)
    assert not [item for item in round_(sent) if item[0] == "Asha"]


def test_only_the_saved_addresses(sent, monkeypatch):
    monkeypatch.setenv("STUDENT_EMAILS", "asha:asha@example.com, rohan:not an address, stranger:x@example.com")
    finish(upload())
    assert round_(sent) == [("Asha", NEW)]


@pytest.mark.parametrize("missing", ["BREVO_API_KEY", "EMAIL_FROM", "STUDENT_EMAILS"])
def test_off_without_the_settings(sent, monkeypatch, missing):
    monkeypatch.setenv(missing, "")
    finish(upload())
    assert round_(sent) == [] and "messages" not in store.load("rev1")


@pytest.mark.parametrize("reply", [httpx.Response(503), httpx.Response(429), httpx.ConnectError("no internet")])
def test_a_busy_service_is_tried_again(sent, monkeypatch, reply):
    monkeypatch.setenv("STUDENT_EMAILS", "asha:asha@example.com")
    finish(upload())
    sent.replies.append(reply)
    messages.send_all()
    assert "Emailed" not in "".join(log())
    assert round_(sent) == [("Asha", NEW)]
    assert round_(sent) == []


def test_it_stops_after_three_tries(sent, monkeypatch):
    monkeypatch.setenv("STUDENT_EMAILS", "asha:asha@example.com")
    finish(upload())
    sent.replies += [httpx.Response(503)] * 9
    for _ in range(5):
        messages.send_all()
    assert len(sent.all) == 3 and log()[-1] == "Could not email Asha. It is in the app"


def test_a_refused_email_is_not_tried_again_and_the_next_one_goes_out(sent):
    finish(upload())
    sent.replies.append(httpx.Response(400, json={"code": "invalid_parameter", "message": "asha@example.com is wrong"}))
    assert len(round_(sent)) == 3
    assert round_(sent) == []
    assert "Could not email Asha. It is in the app" in log() and "example.com" not in json.dumps(store.load("rev1")["log"])


def test_a_limit_for_each_day(sent, monkeypatch):
    monkeypatch.setattr(messages, "MOST_A_DAY", 2)
    finish(upload())
    assert len(round_(sent)) == 2
    assert round_(sent) == []


def test_no_emails_about_old_news(sent):
    revision = upload()
    finish(revision)
    saved = store.load("rev1")
    for entry in saved["log"]:
        entry["at"] = (datetime.now(progress.INDIA) - timedelta(days=2)).isoformat(timespec="seconds")
    store.save(saved)
    assert round_(sent) == []


@pytest.mark.parametrize("change", [{"status": "draft"}, {"status": "archived"}, {"owner": "asha"}])
def test_no_emails_about_these(sent, change):
    finish(upload())
    store.save({**store.load("rev1"), **change})
    assert round_(sent) == []


def test_text_from_a_notice_cannot_change_the_email():
    task = {"title": "<img src=x>", "due": None, "quote": "<a href='https://bad.example'>Click</a>", "kind": "action"}
    subject, body = messages.write("Drive\n<script>", "Asha", "new", [task])
    assert "\n" not in subject
    assert "<img" not in body and "<script" not in body and "href='https://bad" not in body


def test_a_click_wakes_it_up():
    messages._wake.clear()
    upload()
    assert messages._wake.is_set()
