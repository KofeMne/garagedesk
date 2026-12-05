"""Tests for the shop's clock (garagedesk/clock.py). Run with:  uv run pytest"""
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import config
from garagedesk import clock, prompts, store


def test_now_is_the_time_in_lisbon():
    lisbon = datetime.now(ZoneInfo("Europe/Lisbon")).replace(tzinfo=None)
    assert abs(clock.now() - lisbon) < timedelta(seconds=5)
    assert clock.now().tzinfo is None  # compares with the times we store


def test_the_time_zone_comes_from_config(monkeypatch):
    monkeypatch.setattr(config, "TIMEZONE", "Asia/Tokyo")
    tokyo = datetime.now(ZoneInfo("Asia/Tokyo")).replace(tzinfo=None)
    assert abs(clock.now() - tokyo) < timedelta(seconds=5)


def test_the_prompt_uses_the_shop_date(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: date(2030, 1, 7))
    assert "Today is Monday 2030-01-07." in prompts.instruction(store.load_shop())
