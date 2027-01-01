"""Tests for reading a dashboard photo, with the model replaced: no key, no network. Run with:  uv run pytest"""
import json
from types import SimpleNamespace

import pytest

from garagedesk import llm, photos

PHOTO = b"not really a png"


def model_says(monkeypatch, reading, status="completed"):
    """Replace the model with one that returns `reading`, and keep what it was sent."""
    sent = {}

    def read_image(image_b64, mime_type, instruction, question, schema):
        sent.update(mime_type=mime_type, instruction=instruction)
        return SimpleNamespace(status=status, output_text=json.dumps(reading))

    monkeypatch.setattr(llm, "read_image", read_image)
    return sent


def test_a_known_light_becomes_a_note_with_its_service(monkeypatch):
    sent = model_says(monkeypatch, {"is_dashboard": True, "light": "oil pressure", "color": "red",
                                    "service": "oil_change", "urgency": "urgent"})
    reading = photos.read_warning_light(PHOTO, "image/png")
    assert reading.service == "oil_change"
    assert "oil_change" in photos.note(reading) and "urgent" in photos.note(reading)
    assert "oil_change" in sent["instruction"]          # the model is given our list of services


def test_an_invented_service_is_dropped(monkeypatch):
    model_says(monkeypatch, {"is_dashboard": True, "light": "coolant temperature", "color": "red",
                             "service": "radiator_repair", "urgency": "urgent"})
    reading = photos.read_warning_light(PHOTO, "image/png")
    assert reading.service is None
    assert "None of our services" in photos.note(reading)


def test_a_photo_that_is_no_dashboard_keeps_nothing(monkeypatch):
    model_says(monkeypatch, {"is_dashboard": False, "light": "oil pressure", "service": "oil_change"})
    reading = photos.read_warning_light(PHOTO, "image/jpeg")
    assert reading.service is None and reading.light is None
    assert "does not show a car's dashboard" in photos.note(reading)


def test_a_photo_of_a_crashed_car_says_it_is_not_safe_to_drive(monkeypatch):
    model_says(monkeypatch, {"is_dashboard": False, "damage": "serious", "service": "diagnostics"})
    reading = photos.read_warning_light(PHOTO, "image/jpeg")
    assert reading.service is None
    assert "not safe to drive" in photos.note(reading)


def test_a_scratch_is_not_called_unsafe(monkeypatch):
    model_says(monkeypatch, {"is_dashboard": False, "damage": "minor"})
    note = photos.note(photos.read_warning_light(PHOTO, "image/jpeg"))
    assert "small dent" in note and "not safe" not in note


def test_a_cut_reply_is_an_error_not_a_reading(monkeypatch):
    model_says(monkeypatch, {}, status="incomplete")
    with pytest.raises(ValueError):
        photos.read_warning_light(PHOTO, "image/png")


def test_other_file_types_are_refused_before_any_request(monkeypatch):
    sent = model_says(monkeypatch, {"is_dashboard": True})
    assert photos.mime_type("light.PNG") == "image/png"
    assert photos.mime_type("invoice.pdf") is None
    with pytest.raises(ValueError):
        photos.read_warning_light(PHOTO, None)
    assert sent == {}
