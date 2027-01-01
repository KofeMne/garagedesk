"""Tests for the booking record. Run with:  uv run pytest"""
import json

import config
from garagedesk import store
from garagedesk.schemas import Booking

PROPOSAL = {"action": "book", "service": "brake_pads", "service_name": "Front brake pads replacement",
            "price_eur": 120, "start": "2030-01-07T09:00", "end": "2030-01-07T10:30",
            "customer_name": "Test Customer", "phone": "+351 900 000 002", "car": "Dacia Sandero", "plate": "00-GD-01",
            "problem": "Brakes squeak", "urgency": "soon", "mechanic": "Mechanic 1", "lift": "Lift 1"}


def test_demo_bookings_match_the_record():
    demo = json.loads((config.ROOT / "data" / "demo_bookings.json").read_text(encoding="utf-8"))
    for row in demo:
        assert Booking.model_validate(row).model_dump(mode="json").keys() == row.keys()


def test_a_new_booking_is_pending_with_its_reference(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BOOKINGS_FILE", tmp_path / "bookings.json")
    booking = store.add_booking(PROPOSAL)
    assert booking["reference"] == "GD-0001"
    assert booking["status"] == "pending"
    assert booking["start"] == "2030-01-07T09:00"
    assert "action" not in booking            # the proposal's own keys are not stored
    assert store.find_booking("gd-0001") == booking
