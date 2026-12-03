"""Tests for the tools the model calls. Run with:  uv run pytest"""
import json

import config
from garagedesk.tools import run_tool

BOOKING = {"reference": "GD-0001", "status": "confirmed", "service": "oil_change",
           "start": "2030-01-07T09:00", "end": "2030-01-07T10:00",
           "customer_name": "Test Customer", "car": "Test Car", "mechanic": "Mechanic 1", "lift": "Lift 1"}


def use_bookings(tmp_path, monkeypatch, bookings):
    path = tmp_path / "bookings.json"
    path.write_text(json.dumps(bookings), encoding="utf-8")
    monkeypatch.setattr(config, "BOOKINGS_FILE", path)
    return path


def test_find_booking_shows_it_and_changes_nothing(tmp_path, monkeypatch):
    path = use_bookings(tmp_path, monkeypatch, [BOOKING])
    before = path.read_text(encoding="utf-8")
    result = run_tool("find_booking", {"reference": "gd-0001"})
    assert result == {"booking": BOOKING}
    assert "needs_confirmation" not in result
    assert path.read_text(encoding="utf-8") == before


def test_find_booking_unknown_reference(tmp_path, monkeypatch):
    use_bookings(tmp_path, monkeypatch, [BOOKING])
    assert "error" in run_tool("find_booking", {"reference": "GD-0099"})
