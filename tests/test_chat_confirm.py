"""From the agent's answer to the card, the Confirm click and the admin's summary. Run with:  uv run pytest"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import config
from garagedesk import agent, store, summary

CHAT = str(Path(__file__).resolve().parents[1] / "pages" / "chat.py")
PROPOSAL = {"action": "book", "service": "diagnostics", "service_name": "Computer diagnostics", "price_eur": 40,
            "start": "2030-01-07T09:00", "end": "2030-01-07T10:00", "customer_name": "Ana Demo",
            "phone": "+351900000001", "car": "Dacia Sandero", "mechanic": "Mechanic 1", "lift": None}


@pytest.fixture
def chat(tmp_path, monkeypatch):
    """A chat in which the agent has just prepared a booking: its card is on the page."""
    monkeypatch.setattr(config, "BOOKINGS_FILE", tmp_path / "bookings.json")
    monkeypatch.setattr(config, "API_KEY", "not-used")
    monkeypatch.setattr(agent, "reply", lambda *args: ("Please press Confirm.", "id-1", [], PROPOSAL))
    return AppTest.from_file(CHAT, default_timeout=30).run().chat_input[0].set_value("Book it").run()


def test_confirm_gives_the_customer_a_reference_and_the_admin_a_summary(chat, monkeypatch):
    monkeypatch.setattr(summary, "write", lambda booking: "Dacia Sandero, diagnostics.")
    chat.button[0].click().run()                          # Confirm
    assert "GD-0001" in chat.chat_message[-1].markdown[0].value
    assert store.find_booking("GD-0001")["admin_summary"] == "Dacia Sandero, diagnostics."
    assert chat.session_state["summary_for"] is None


def test_cancel_takes_the_card_away_and_books_nothing(chat):
    chat.button[1].click().run()                          # Cancel
    assert chat.session_state["proposal"] is None
    assert store.load_bookings() == []


def test_a_note_for_the_model_survives_a_failed_call(chat, monkeypatch):
    chat.button[1].click().run()
    note = chat.session_state["note"]

    def fail(*args):
        raise RuntimeError("Gemini is down")

    monkeypatch.setattr(agent, "reply", fail)
    chat.chat_input[0].set_value("Hello?").run()
    assert note and chat.session_state["note"] == note
