"""Tests for the tools the model calls. Run with:  uv run pytest"""
import json
from datetime import datetime

import pytest

import config
from garagedesk import clock, store
from garagedesk.tools import TOOLS, run_tool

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



@pytest.fixture
def new_year(monkeypatch):
    """It is Tuesday 1 January 2030, 07:00 in the shop."""
    monkeypatch.setattr(clock, "now", lambda: datetime(2030, 1, 1, 7, 0))


def test_check_availability_gives_the_five_next_free_days(tmp_path, monkeypatch, new_year):
    use_bookings(tmp_path, monkeypatch, [])
    result = run_tool("check_availability", {"service": "oil_change"})        # no day: the soonest
    assert [d["day"] for d in result["free_days"]] == ["2030-01-02", "2030-01-03", "2030-01-04",
                                                       "2030-01-07", "2030-01-08"]   # New Year and the weekend skipped
    assert result["free_days"][0]["free_starts"][0] == "08:30"
    assert "note" not in result


def test_check_availability_on_a_closed_day_starts_at_the_next_free_one(tmp_path, monkeypatch, new_year):
    use_bookings(tmp_path, monkeypatch, [])
    result = run_tool("check_availability", {"service": "oil_change", "day": "2030-01-05"})   # a Saturday
    assert result["free_days"][0]["day"] == "2030-01-07"
    assert "Nothing free on 2030-01-05" in result["note"]


def test_check_availability_never_starts_in_the_past(tmp_path, monkeypatch, new_year):
    use_bookings(tmp_path, monkeypatch, [])
    result = run_tool("check_availability", {"service": "oil_change", "day": "2029-12-20"})
    assert result["free_days"][0]["day"] == "2030-01-02"          # today is New Year's Day: closed


def test_check_availability_on_a_holiday_says_why(tmp_path, monkeypatch, new_year):
    use_bookings(tmp_path, monkeypatch, [])
    result = run_tool("check_availability", {"service": "oil_change", "day": "2030-12-25"})
    assert result["free_days"][0]["day"] == "2030-12-26"
    assert "closed for Christmas Day" in result["note"]


def test_the_documentation_has_every_tool_and_parameter():
    text = (config.ROOT / "docs" / "TOOLS.md").read_text(encoding="utf-8")
    for name, (model, _, _) in TOOLS.items():
        section = text.split(f"\n## {name}\n", 1)[1].split("\n## ", 1)[0]
        if name == "cancel_booking":                      # "the same parameters as find_booking"
            assert model.model_fields.keys() == TOOLS["find_booking"][0].model_fields.keys()
            continue
        for parameter in model.model_fields:
            assert f"| `{parameter}` |" in section, f"{name}: {parameter}"


REQUEST = {"service": "oil_change", "start": "2030-01-02T09:00", "customer_name": "Ana Demo",
           "phone": "912 000 111", "car": "Dacia Sandero"}


def test_book_slot_prepares_a_card_with_our_price_and_end(tmp_path, monkeypatch, new_year):
    monkeypatch.setattr(config, "BOOKINGS_FILE", tmp_path / "bookings.json")
    proposal = run_tool("book_slot", REQUEST)["proposal"]
    assert (proposal["price_eur"], proposal["end"]) == (65, "2030-01-02T10:00")
    assert not config.BOOKINGS_FILE.exists()                 # a card, not a booking


@pytest.mark.parametrize("start", ["2029-12-31T09:00",       # past
                                   "2030-01-02T09:07",       # not on a slot
                                   "2030-01-01T09:00",       # a holiday
                                   "2030-01-02T12:00"])      # runs over lunch
def test_book_slot_refuses_a_time_we_would_not_offer(tmp_path, monkeypatch, new_year, start):
    monkeypatch.setattr(config, "BOOKINGS_FILE", tmp_path / "bookings.json")
    assert "is not free" in run_tool("book_slot", {**REQUEST, "start": start})["error"]


def test_book_slot_says_what_is_wrong_with_the_arguments():
    assert run_tool("book_slot", {**REQUEST, "start": "2030-01-02T09:00Z"})["error"].startswith("Invalid start")
    assert "name is missing" in run_tool("book_slot", {**REQUEST, "customer_name": " "})["error"]


def test_the_admins_note_is_not_shown_to_the_customer(tmp_path, monkeypatch, new_year):
    monkeypatch.setattr(config, "BOOKINGS_FILE", tmp_path / "bookings.json")
    store.add_booking(run_tool("book_slot", REQUEST)["proposal"])
    store.update_booking("GD-0001", admin_note="asks for discounts")
    for tool in ("find_booking", "cancel_booking"):
        result = run_tool(tool, {"reference": "GD-0001", "phone": "912000111"})
        assert "error" not in result and "discounts" not in json.dumps(result)
