"""The customer hears in the chat when the workshop answers. Run with:  uv run pytest"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import config
from garagedesk import admin, notify, store

CHAT = str(Path(__file__).resolve().parents[1] / "pages" / "chat.py")
DEMO = config.ROOT / "data" / "demo_bookings.json"


@pytest.fixture
def bookings(tmp_path, monkeypatch):
    """The demo bookings; GD-0003 is pending."""
    path = tmp_path / "bookings.json"
    path.write_text(DEMO.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(config, "BOOKINGS_FILE", path)
    return path


def test_a_confirmation_is_told_once(bookings):
    known = {"GD-0003": "pending"}
    assert notify.changes(known) == []
    admin.change_status("GD-0003", "confirmed")
    [(ref, status, text)] = notify.changes(known)
    assert (ref, status) == ("GD-0003", "confirmed") and "confirmed" in text
    known[ref] = status                                   # what the page does after telling
    assert notify.changes(known) == []


def test_watching_stops_once_every_booking_is_final():
    assert notify.watching({"GD-0003": "pending"})
    assert not notify.watching({"GD-0003": "done", "GD-0004": "cancelled"})
    assert not notify.watching({})


def test_the_chat_shows_the_workshop_answer(bookings, monkeypatch):
    monkeypatch.setattr(config, "API_KEY", "not-used")   # the page needs a key; no model is called here
    at = AppTest.from_file(CHAT, default_timeout=30)
    for key, value in {"messages": [], "previous_id": None, "proposal": None, "note": "", "tool_log": [],
                       "my_bookings": {"GD-0003": "pending"}}.items():
        at.session_state[key] = value
    at.run()
    assert not at.chat_message                           # nothing to tell yet

    admin.change_status("GD-0003", "cancelled")          # the workshop refuses it
    at.run()                                             # what the next check does

    [message] = at.chat_message
    assert "could not take booking **GD-0003**" in message.markdown[0].value
    assert at.session_state["my_bookings"] == {"GD-0003": "cancelled"}
    assert "GD-0003 to cancelled" in at.session_state["note"]   # the agent learns it with the next message
    assert store.find_booking("GD-0003")["status"] == "cancelled"
