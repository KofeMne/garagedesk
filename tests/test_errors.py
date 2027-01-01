"""The chat explains a failed Gemini call in plain words, and always shows the AI notice.
Run with:  uv run pytest"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import config
from garagedesk import errors

CHAT = str(Path(__file__).resolve().parents[1] / "pages" / "chat.py")


class ApiError(Exception):
    """Like the errors of the Interactions API: the status is in `status_code`.
    tests/test_llm_retry.py checks the real ones."""
    def __init__(self, status_code):
        super().__init__("secret details from the API")
        self.status_code = status_code


def api_error(code):
    return ApiError(code)


@pytest.mark.parametrize("code, text, start_over", [
    (429, errors.BUSY, False),
    (500, errors.DOWN, False),
    (503, errors.DOWN, False),
    (404, errors.LOST, True),
    (400, errors.BROKEN, False),
    (403, errors.BROKEN, False),
])
def test_each_status_gets_its_message(code, text, start_over):
    assert errors.user_message(api_error(code)) == (text, start_over)


def test_an_error_without_a_status_gets_a_plain_message():
    assert errors.user_message(ConnectionError("network down")) == (errors.UNKNOWN, False)


@pytest.fixture
def chat(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "API_KEY", "not-used")
    monkeypatch.setattr(config, "BOOKINGS_FILE", tmp_path / "bookings.json")
    return AppTest.from_file(CHAT, default_timeout=30)


def test_the_chat_says_it_is_an_ai(chat):
    chat.run()
    notice = "You are chatting with an AI assistant. A person at the workshop confirms every booking."
    assert notice in chat.main.markdown[1].value              # the line under the title, with its badge
    assert "AI assistant" in chat.main.markdown[1].value
    [first] = chat.chat_message
    assert first.name == "assistant" and notice in first.markdown[0].value   # and the first message


def failing_reply(code):
    def reply(*args, **kwargs):
        raise api_error(code)
    return reply


def test_a_busy_api_shows_a_wait_message_not_the_raw_error(chat, monkeypatch):
    from garagedesk import agent
    monkeypatch.setattr(agent, "reply", failing_reply(429))
    chat.run()
    chat.session_state["previous_id"] = "kept"
    chat.chat_input[0].set_value("My brakes squeak").run()
    last = chat.chat_message[-1].markdown[0].value
    assert last == errors.BUSY
    assert "secret details" not in last
    assert chat.session_state["previous_id"] == "kept"        # the conversation goes on after waiting


def test_a_lost_conversation_starts_a_new_one(chat, monkeypatch):
    from garagedesk import agent
    monkeypatch.setattr(agent, "reply", failing_reply(404))
    chat.run()
    chat.session_state["previous_id"] = "gone"
    chat.chat_input[0].set_value("Hello again").run()
    assert chat.chat_message[-1].markdown[0].value == errors.LOST
    assert chat.session_state["previous_id"] is None


def test_a_booking_card_says_what_is_stored_and_for_how_long(chat):
    chat.run()
    chat.session_state["proposal"] = {
        "action": "book", "service": "oil_change", "service_name": "Oil change", "price_eur": 60,
        "start": "2030-01-07T09:00", "end": "2030-01-07T10:00", "customer_name": "Test Customer",
        "phone": "+351900000002", "car": "Dacia Sandero", "mechanic": "Mechanic 1", "lift": None}
    chat.run()
    [notice] = [c.value for c in chat.caption if "personal data" in c.value]
    assert "delete them when the course ends" in notice and "don't enter real personal data" in notice
