"""Under an answer with free times, the chat shows the other free days in a table. Run with:  uv run pytest"""
from pathlib import Path

from streamlit.testing.v1 import AppTest

import config

CHAT = str(Path(__file__).resolve().parents[1] / "pages" / "chat.py")

FREE_DAYS = [{"day": f"2030-01-0{n}", "weekday": "", "free_starts": ["08:30", "09:00", f"1{n}:00"]}
             for n in (1, 2, 3, 4, 7)]


def answer_with(tool_log):
    def reply(message, previous_id=None, note="", photo=None):
        return "The first free day is Tuesday 1 January, from 08:30.", "id-1", tool_log, None
    return reply


def run_chat(monkeypatch, tmp_path, tool_log):
    from garagedesk import agent
    monkeypatch.setattr(config, "API_KEY", "not-used")
    monkeypatch.setattr(config, "BOOKINGS_FILE", tmp_path / "bookings.json")
    monkeypatch.setattr(agent, "reply", answer_with(tool_log))
    at = AppTest.from_file(CHAT, default_timeout=30).run()
    return at.chat_input[0].set_value("Oil change, as soon as possible").run()


def test_the_other_four_days_are_in_a_table(monkeypatch, tmp_path):
    at = run_chat(monkeypatch, tmp_path, [{"tool": "check_availability", "arguments": {},
                                           "result": {"free_days": FREE_DAYS}}])
    table = at.table[0].value
    assert list(table.index) == ["Wed 02 Jan", "Thu 03 Jan", "Fri 04 Jan", "Mon 07 Jan"]   # not the first day
    assert list(table["Free start times"])[0] == "08:30, 09:00, 12:00"     # start times, no ranges
    assert at.chat_message[-1].markdown[0].value.startswith("The first free day")


def test_no_table_without_free_times(monkeypatch, tmp_path):
    at = run_chat(monkeypatch, tmp_path, [{"tool": "get_service_price", "arguments": {}, "result": {}}])
    assert not at.table
