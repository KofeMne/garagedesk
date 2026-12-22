"""Tests for what the admin can do. Run with:  uv run pytest"""
import json
from datetime import date, datetime

import pytest

import config
from garagedesk import admin, store

DEMO = config.ROOT / "data" / "demo_bookings.json"


@pytest.fixture
def bookings(tmp_path, monkeypatch):
    """The demo bookings (GD-0001 done, GD-0002 done, GD-0003 pending), in a file of the test's own."""
    path = tmp_path / "bookings.json"
    path.write_text(DEMO.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(config, "BOOKINGS_FILE", path)
    return path


def test_confirming_a_request_moves_it_to_upcoming(bookings):
    assert [b["reference"] for b in admin.requests()] == ["GD-0003"]
    assert admin.change_status("GD-0003", "confirmed") == "GD-0003 is now confirmed."
    assert admin.requests() == []
    assert [b["reference"] for b in admin.upcoming()] == ["GD-0003"]


def test_a_step_the_status_flow_does_not_allow_changes_nothing(bookings):
    before = bookings.read_text(encoding="utf-8")
    assert "cannot become done" in admin.change_status("GD-0003", "done")      # pending -> done: skip
    assert "cannot become confirmed" in admin.change_status("GD-0001", "confirmed")  # done is final
    assert "no booking" in admin.change_status("GD-0999", "confirmed")
    assert bookings.read_text(encoding="utf-8") == before


def test_done_keeps_the_note_for_the_next_visit(bookings):
    admin.change_status("GD-0003", "confirmed")
    admin.change_status("GD-0003", "done", "  Pads replaced, discs OK.  ")
    booking = store.find_booking("GD-0003")
    assert booking["status"] == "done" and booking["admin_note"] == "Pads replaced, discs OK."


def test_history_finds_the_car_however_the_plate_is_written(bookings):
    assert [b["reference"] for b in admin.history("00 gd 01")] == ["GD-0001", "GD-0002", "GD-0003"]
    assert admin.history("") == []
    assert admin.plates() == ["00-GD-01"]


def test_urgent_requests_come_first(bookings):
    rows = json.loads(bookings.read_text(encoding="utf-8"))
    rows.append({**rows[2], "reference": "GD-0004", "urgency": "urgent", "start": "2026-12-10T09:00"})
    bookings.write_text(json.dumps(rows), encoding="utf-8")
    assert [b["reference"] for b in admin.requests()] == ["GD-0004", "GD-0003"]
    assert admin.counts(today=date(2026, 12, 9)) == {"pending": 2, "urgent": 1, "today": 1}


def test_the_password(monkeypatch):
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "")
    assert not admin.password_ok("")                     # no password set: nobody gets in
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "garage")
    assert admin.password_ok("garage") and not admin.password_ok("Garage")


def test_history_by_phone_shows_every_car_of_the_customer(bookings):
    store.add_booking({"service": "oil_change", "service_name": "Oil change", "price_eur": 60,
                       "start": "2030-01-07T09:00", "end": "2030-01-07T10:00", "customer_name": "Ana Demo",
                       "phone": "+351900000001", "car": "Renault Clio", "mechanic": "Mechanic 1"})
    visits = admin.customer_history("+351 900 000 001")
    assert [b["reference"] for b in visits] == ["GD-0001", "GD-0002", "GD-0003", "GD-0004"]
    assert {b["car"] for b in visits} == {"Dacia Sandero", "Renault Clio"}   # no plate needed
    assert admin.customer_history("900 000 001") == visits                   # without the country code
    assert admin.customer_history("0001") == []                              # too few digits
    assert admin.customer_history("+351 900 000 002") == []


NEW_BOOKING = {"service": "brake_pads", "start": datetime(2030, 1, 7, 9, 0), "customer_name": "Rui Demo",
               "phone": "912 345 678", "car": "Renault Clio", "plate": None, "problem": "Brakes squeak",
               "urgency": "soon"}


def test_the_admin_adds_a_booking_taken_by_phone(bookings):
    booking, message = admin.add_booking(**NEW_BOOKING)
    assert booking["status"] == "confirmed"                 # no request to confirm: the admin took it
    assert booking["reference"] == "GD-0004" and booking["reference"] in message
    assert booking["end"] == "2030-01-07T10:30"              # brake pads take 90 minutes
    assert booking["mechanic"] and booking["lift"]           # chosen by the scheduling rules
    assert booking["phone"] == "912345678" and booking["price_eur"] == 120
    assert store.find_booking("GD-0004") == booking


def test_a_booking_by_phone_is_checked_like_one_from_the_chat(bookings):
    assert admin.add_booking(**{**NEW_BOOKING, "phone": "12345"})[0] is None
    assert "phone" in admin.add_booking(**{**NEW_BOOKING, "phone": "12345"})[1]
    assert admin.add_booking(**{**NEW_BOOKING, "customer_name": " "}) == (None, "Fill in the customer's name.")
    saturday = {**NEW_BOOKING, "start": datetime(2030, 1, 5, 9, 0)}
    assert "no longer free" in admin.add_booking(**saturday)[1]
    assert len(store.load_bookings()) == 3                   # nothing was saved


def test_a_taken_time_disappears_from_the_free_times(bookings):
    nine = datetime(2030, 1, 7, 9, 0)
    for _ in range(3):                                       # three lifts
        admin.add_booking(**NEW_BOOKING)
    assert nine not in admin.free_times("brake_pads", date(2030, 1, 7))
    assert "no longer free" in admin.add_booking(**NEW_BOOKING)[1]
    assert nine in admin.free_times("diagnostics", date(2030, 1, 7))   # no lift needed: a mechanic is free


def test_the_form_opens_on_the_first_free_day(bookings, monkeypatch):
    from garagedesk import clock
    monkeypatch.setattr(clock, "now", lambda: datetime(2030, 1, 4, 19, 0))   # Friday evening, closed
    assert admin.first_free_day("oil_change") == date(2030, 1, 7)          # Monday
