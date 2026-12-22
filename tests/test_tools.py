"""Tests for the tools the model calls. Run with:  uv run pytest"""
import json

import pytest

import config
from garagedesk.tools import run_tool

BOOKING = {"reference": "GD-0001", "status": "confirmed", "service": "oil_change",
           "start": "2030-01-07T09:00", "end": "2030-01-07T10:00",
           "customer_name": "Test Customer", "phone": "+351900000002", "car": "Test Car",
           "mechanic": "Mechanic 1", "lift": "Lift 1"}
PHONE = "+351 900 000 002"   # as the customer types it


def use_bookings(tmp_path, monkeypatch, bookings):
    path = tmp_path / "bookings.json"
    path.write_text(json.dumps(bookings), encoding="utf-8")
    monkeypatch.setattr(config, "BOOKINGS_FILE", path)
    return path


def test_find_booking_shows_it_and_changes_nothing(tmp_path, monkeypatch):
    path = use_bookings(tmp_path, monkeypatch, [BOOKING])
    before = path.read_text(encoding="utf-8")
    result = run_tool("find_booking", {"reference": "gd-0001", "phone": PHONE})
    assert result == {"booking": BOOKING}
    assert "needs_confirmation" not in result
    assert path.read_text(encoding="utf-8") == before


def test_find_booking_unknown_reference(tmp_path, monkeypatch):
    use_bookings(tmp_path, monkeypatch, [BOOKING])
    assert "error" in run_tool("find_booking", {"reference": "GD-0099", "phone": PHONE})


def test_find_booking_needs_the_phone_it_was_made_with(tmp_path, monkeypatch):
    use_bookings(tmp_path, monkeypatch, [BOOKING])
    assert run_tool("find_booking", {"reference": "GD-0001"})["error"].startswith("Invalid phone")
    wrong_phone = run_tool("find_booking", {"reference": "GD-0001", "phone": "+351 900 000 003"})
    wrong_reference = run_tool("find_booking", {"reference": "GD-0099", "phone": PHONE})
    assert "booking" not in wrong_phone
    assert "Test Customer" not in str(wrong_phone) and "900000002" not in str(wrong_phone)
    # the same answer for both: it does not tell a guesser that GD-0001 exists
    assert wrong_phone["error"].replace("GD-0001", "") == wrong_reference["error"].replace("GD-0099", "")
    assert "booking" in run_tool("find_booking", {"reference": "GD-0001", "phone": "900 000 002"})  # no +351


def test_a_booking_without_a_phone_is_never_shown(tmp_path, monkeypatch):
    use_bookings(tmp_path, monkeypatch, [{**BOOKING, "phone": None}])
    assert "error" in run_tool("find_booking", {"reference": "GD-0001", "phone": PHONE})


def test_cancel_booking_needs_the_phone_and_changes_nothing_yet(tmp_path, monkeypatch):
    path = use_bookings(tmp_path, monkeypatch, [BOOKING])
    before = path.read_text(encoding="utf-8")
    assert "error" in run_tool("cancel_booking", {"reference": "GD-0001", "phone": "+351 900 000 003"})
    result = run_tool("cancel_booking", {"reference": "GD-0001", "phone": PHONE})
    assert result["needs_confirmation"] and result["proposal"]["action"] == "cancel"
    assert path.read_text(encoding="utf-8") == before      # only the Confirm click cancels


@pytest.mark.parametrize("status", ["done", "missed", "cancelled"])
def test_only_an_open_booking_can_be_cancelled(tmp_path, monkeypatch, status):
    use_bookings(tmp_path, monkeypatch, [{**BOOKING, "status": status}])
    result = run_tool("cancel_booking", {"reference": "GD-0001", "phone": PHONE})
    assert "needs_confirmation" not in result
    assert f"is {status}" in result["error"]
