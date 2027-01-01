"""The customer's Confirm click: what is saved, and the summary for the admin. Run with:  uv run pytest"""
import json
import threading
from datetime import datetime
from types import SimpleNamespace

import pytest

import config
from garagedesk import bookings, clock, llm, store

PROPOSAL = {"action": "book", "service": "brake_pads", "service_name": "Front brake pads replacement",
            "price_eur": 120, "start": "2030-01-07T09:00", "end": "2030-01-07T10:30",
            "customer_name": "Ana Demo", "phone": "+351900000001", "car": "Dacia Sandero", "plate": "00-GD-01",
            "problem": "Brakes squeak", "urgency": "soon", "mechanic": "Mechanic 1", "lift": "Lift 1"}


@pytest.fixture(autouse=True)
def empty_store(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BOOKINGS_FILE", tmp_path / "bookings.json")


def gemini_writes(monkeypatch, output, status="completed"):
    sent = {}

    def write_json(text, instruction, schema):
        sent["text"] = text
        return SimpleNamespace(status=status, output_text=output)

    monkeypatch.setattr(llm, "write_json", write_json)
    return sent


def test_confirm_saves_a_pending_booking_with_its_summary(monkeypatch):
    gemini_writes(monkeypatch, json.dumps({"summary": "Dacia Sandero, squeaking brakes, soon."}))
    result = bookings.confirm(PROPOSAL)
    bookings.add_summary(result.reference)
    booking = store.find_booking("GD-0001")
    assert (result.reference, result.status, booking["status"]) == ("GD-0001", "pending", "pending")
    assert booking["admin_summary"] == "Dacia Sandero, squeaking brakes, soon."
    assert "GD-0001" in result.text and "GD-0001" in result.note


def test_gemini_does_not_get_the_name_phone_or_plate(monkeypatch):
    sent = gemini_writes(monkeypatch, json.dumps({"summary": "Squeaking brakes."}))
    bookings.confirm(PROPOSAL)
    bookings.add_summary("GD-0001")
    assert "Brakes squeak" in sent["text"]
    assert not any(private in sent["text"] for private in ("Ana", "900000001", "00-GD-01"))


@pytest.mark.parametrize("output, status", [
    ("", "incomplete"), ("not json", "completed"), (json.dumps({"summary": "x" * 500}), "completed")])
def test_a_bad_summary_is_dropped_and_the_booking_stays(monkeypatch, output, status):
    gemini_writes(monkeypatch, output, status)
    assert bookings.confirm(PROPOSAL).status == "pending"
    bookings.add_summary("GD-0001")
    assert store.find_booking("GD-0001")["admin_summary"] is None


def test_the_booking_stays_when_gemini_is_down():       # conftest.py: every call to Gemini raises
    assert bookings.confirm(PROPOSAL).status == "pending"
    bookings.add_summary("GD-0001")
    assert store.find_booking("GD-0001")["admin_summary"] is None


def test_a_slot_taken_meanwhile_is_not_booked():
    for number in (1, 2, 3):                            # all three lifts busy at that time
        store.add_booking({**PROPOSAL, "mechanic": f"Mechanic {number}", "lift": f"Lift {number}"})
    before = store.load_bookings()
    result = bookings.confirm(PROPOSAL)
    assert result.status is None and "no longer free" in result.text
    assert store.load_bookings() == before


def test_decline_changes_nothing():
    assert bookings.decline().status is None
    assert store.load_bookings() == []


def test_a_card_left_open_past_its_time_is_not_booked(monkeypatch):
    monkeypatch.setattr(clock, "now", lambda: datetime(2030, 1, 7, 9, 1))     # the card says 09:00
    assert bookings.confirm(PROPOSAL).status is None
    assert store.load_bookings() == []


def test_customers_who_confirm_at_the_same_moment_get_their_own_booking():
    """Three lifts are free and five customers press Confirm together: three bookings, three references."""
    together, results = threading.Barrier(5), []

    def click():
        together.wait()
        results.append(bookings.confirm(PROPOSAL))

    threads = [threading.Thread(target=click) for _ in range(5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    saved = store.load_bookings()
    assert sorted(b["reference"] for b in saved) == ["GD-0001", "GD-0002", "GD-0003"]
    assert {b["lift"] for b in saved} == {"Lift 1", "Lift 2", "Lift 3"}
    assert sum(r.status is None for r in results) == 2
