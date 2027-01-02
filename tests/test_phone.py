"""The phone number is required for a booking, checked, and stored in one form. Run with:  uv run pytest"""
import json

import pytest
from pydantic import ValidationError

import config
from garagedesk import store
from garagedesk.schemas import BookSlot, phone_key, same_phone
from garagedesk.tools import run_tool

ARGS = {"service": "oil_change", "start": "2030-01-07T09:00", "customer_name": "Test Customer",
        "car": "Dacia Sandero"}


@pytest.fixture(autouse=True)
def no_bookings(tmp_path, monkeypatch):
    path = tmp_path / "bookings.json"
    path.write_text(json.dumps([]), encoding="utf-8")
    monkeypatch.setattr(config, "BOOKINGS_FILE", path)


@pytest.mark.parametrize("written", ["+351 912 345 678", "+351-912-345-678", "+351912345678",
                                     "00351 912 345 678", " +351 (912) 345.678 "])
def test_the_same_phone_written_differently_is_one_phone(written):
    assert phone_key(written) == "+351912345678"


def test_a_booking_stores_the_phone_in_one_form():
    args = BookSlot.model_validate({**ARGS, "phone": "912 345 678"})
    assert args.phone == "912345678"


@pytest.mark.parametrize("bad", ["", "not given", "12345", "call me", "+351 912 345 678 999 999", "912-ABC-678"])
def test_a_phone_that_is_not_one_is_refused(bad):
    with pytest.raises(ValidationError):
        BookSlot.model_validate({**ARGS, "phone": bad})


def test_book_slot_without_a_phone_tells_the_model_to_ask_for_it():
    result = run_tool("book_slot", ARGS)
    assert "needs_confirmation" not in result
    assert result["error"].startswith("Invalid phone")


def test_book_slot_with_a_phone_puts_it_on_the_proposal():
    result = run_tool("book_slot", {**ARGS, "phone": "+351 912 345 678"})
    assert result["needs_confirmation"]
    assert result["proposal"]["phone"] == "+351912345678"


@pytest.mark.parametrize("typed, stored", [
    ("+351 912 345 678", "912345678"),      # booked without the country code, looked up with it
    ("00351 912 345 678", "912345678"),
    ("912 345 678", "+351912345678"),       # and the other way round
    ("912 345 678", "912345678"),
])
def test_the_country_code_may_be_left_out_on_either_side(typed, stored):
    assert same_phone(typed, stored)


@pytest.mark.parametrize("typed, stored", [
    ("+351 912 345 679", "912345678"),      # another number
    ("+34 912 345 678", "+351912345678"),   # the same digits in another country
    ("345 678", "912345678"),               # too short to tell customers apart
    ("99999 912 345 678", "912345678"),     # longer than any country code
    ("", "912345678"),
])
def test_another_phone_does_not_match(typed, stored):
    assert not same_phone(typed, stored)


def test_a_booking_made_without_the_country_code_is_found_with_it():
    booking = store.add_booking({**run_tool("book_slot", {**ARGS, "phone": "912345678"})["proposal"]})
    found = run_tool("find_booking", {"reference": booking["reference"], "phone": "+351 912 345 678"})
    assert found["booking"]["reference"] == booking["reference"]
