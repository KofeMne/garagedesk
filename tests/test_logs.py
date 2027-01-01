"""Tests for logging (garagedesk/logs.py). Offline, no key. Run with:  uv run pytest"""
import logging
from types import SimpleNamespace

import pytest

from garagedesk import agent, llm, logs, tools


@pytest.fixture
def caplog_garagedesk(caplog):
    logs.log.propagate = True  # setup() turns it off; caplog listens on the root logger
    caplog.set_level(logging.INFO, logger="garagedesk")
    yield caplog
    logs.log.propagate = False


def test_span_logs_its_name_time_and_fields(caplog_garagedesk):
    with logs.span("work", step=1) as info:
        info["result"] = "ok"
    line = caplog_garagedesk.records[-1].getMessage()
    assert line.startswith("work ms=") and "step=1" in line and "result=ok" in line


def test_span_logs_an_error_and_raises_it(caplog_garagedesk):
    with pytest.raises(ValueError):
        with logs.span("work"):
            raise ValueError("boom")
    record = caplog_garagedesk.records[-1]
    assert record.levelname == "ERROR" and "error=ValueError" in record.getMessage()


def test_setup_adds_one_handler_however_often_it_runs():
    logs.setup()
    logs.setup()
    assert sum(getattr(h, "_garagedesk", False) for h in logs.log.handlers) == 1


def test_a_gemini_call_is_timed_without_the_message(caplog_garagedesk, monkeypatch):
    fake = SimpleNamespace(status="completed", steps=[])
    monkeypatch.setattr(llm, "client", lambda: SimpleNamespace(
        interactions=SimpleNamespace(create=lambda **kwargs: fake)))
    llm.ask("<message>My plate is AA-00-BB</message>", None, "instruction", [])
    line = caplog_garagedesk.records[-1].getMessage()
    assert line.startswith("llm.ask ms=") and "status=completed" in line and "tool_calls=0" in line
    assert "AA-00-BB" not in line


def test_a_tool_call_is_logged_with_what_it_found(caplog_garagedesk):
    tools.run_tool("search_shop_docs", {"question": "pay with MB WAY"})
    line = caplog_garagedesk.records[-1].getMessage()
    assert "tool=search_shop_docs" in line and "sections=price_list#payment" in line and "top_score=" in line


def test_a_failed_tool_call_is_a_warning(caplog_garagedesk):
    tools.run_tool("find_booking", {})
    record = caplog_garagedesk.records[-1]
    assert record.levelname == "WARNING" and "tool=find_booking" in record.getMessage()


def test_what_the_customer_wrote_is_not_logged_when_a_tool_fails(caplog_garagedesk):
    tools.run_tool("book_slot", {"service": "oil_change", "start": "2030-01-07T09:00", "customer_name": "Ana",
                                 "phone": "912000111", "car": "Ana's old car"})
    tools.run_tool("Ana's tool", {})
    lines = [r.getMessage() for r in caplog_garagedesk.records]
    assert any("tool=book_slot invalid=car" in line for line in lines)
    assert not any("Ana" in line for line in lines)


def test_one_agent_turn_is_logged_without_the_customer_text(caplog_garagedesk, monkeypatch):
    call = SimpleNamespace(type="function_call", id="c1", name="search_shop_docs",
                           arguments={"question": "pay with MB WAY"})
    replies = iter([SimpleNamespace(id="r1", status="completed", steps=[call], output_text=""),
                    SimpleNamespace(id="r2", status="completed", steps=[], output_text="Yes, MB WAY is fine.")])
    monkeypatch.setattr(llm, "ask", lambda *args: next(replies))
    text, *_ = agent.reply("Hi, I'm Ana, can I pay with MB WAY?")
    assert text == "Yes, MB WAY is fine."
    lines = [r.getMessage() for r in caplog_garagedesk.records]
    assert any(l.startswith("agent.reply ms=") and "tools=search_shop_docs" in l for l in lines)
    assert not any("Ana" in l for l in lines)
