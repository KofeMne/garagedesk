"""Tests for logging (garagedesk/logs.py). Offline, no key. Run with:  uv run pytest"""
import logging
from types import SimpleNamespace

import pytest

from garagedesk import llm, logs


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
