"""Confirm on a cancellation checks the booking again at the click. Run with:  uv run pytest"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import config
from garagedesk import admin, store

CHAT = str(Path(__file__).resolve().parents[1] / "pages" / "chat.py")
DEMO = config.ROOT / "data" / "demo_bookings.json"


@pytest.fixture
def chat(tmp_path, monkeypatch):
    """The chat with the demo bookings (GD-0003 pending) and a cancellation of GD-0003 waiting for Confirm."""
    path = tmp_path / "bookings.json"
    path.write_text(DEMO.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(config, "BOOKINGS_FILE", path)
    monkeypatch.setattr(config, "API_KEY", "not-used")
    at = AppTest.from_file(CHAT, default_timeout=30).run()
    at.session_state["proposal"] = {"action": "cancel", **store.find_booking("GD-0003")}
    return at.run()


def test_confirm_cancels_an_open_booking(chat):
    chat.button[0].click().run()                          # Confirm
    assert store.find_booking("GD-0003")["status"] == "cancelled"
    assert "is cancelled" in chat.chat_message[-1].markdown[0].value


def test_confirm_does_not_cancel_a_booking_the_workshop_has_finished(chat):
    admin.change_status("GD-0003", "confirmed")
    admin.change_status("GD-0003", "done")                # meanwhile, in the workshop
    chat.button[0].click().run()
    assert store.find_booking("GD-0003")["status"] == "done"
    assert "was not cancelled" in chat.chat_message[-1].markdown[0].value
    assert chat.session_state["proposal"] is None
