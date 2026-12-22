"""The car a customer gives must be a make we know and a model. Run with:  uv run pytest"""
import pytest
from pydantic import ValidationError

from garagedesk import cars
from garagedesk.schemas import BookSlot
from garagedesk.tools import run_tool


@pytest.mark.parametrize("given, stored", [
    ("Dacia Sandero", "Dacia Sandero"),
    ("dacia sandero", "Dacia Sandero"),                   # as we write it
    ("vw golf 1.6 tdi", "Volkswagen Golf 1.6 tdi"),       # a short name, and what the customer added
    ("Mercedes c class", "Mercedes-Benz C-Class"),
    ("citroen c3", "Citroën C3"),                         # without the accent
    ("Range Rover Evoque", "Land Rover Range Rover Evoque"),
    ("Peugeot 2008", "Peugeot 2008"),                     # not the 208
    ("BMW 320d", "BMW 320d"),                             # a model we do not list is accepted
    ("  ford   transit connect ", "Ford Transit Connect"),
])
def test_a_known_make_and_a_model_is_stored_in_one_form(given, stored):
    assert cars.normalize(given) == stored


def test_a_make_without_a_model_asks_for_the_model():
    with pytest.raises(ValueError, match="which Dacia model"):
        cars.normalize("Dacia")


@pytest.mark.parametrize("bad", ["Ladaa Niva", "my car", "", "Test Car", "Golf"])
def test_an_unknown_make_is_refused(bad):
    with pytest.raises(ValueError, match="make we know"):
        cars.normalize(bad)


def test_every_make_has_models_and_every_alias_a_make():
    assert all(cars.models(make) for make in cars.makes())
    for alias in cars._data()["aliases"]:
        assert cars.normalize(f"{alias} X1").split()[0] in " ".join(cars.makes())


def test_book_slot_tells_the_model_what_to_ask(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config, "BOOKINGS_FILE", tmp_path / "bookings.json")
    args = {"service": "oil_change", "start": "2030-01-07T09:00", "customer_name": "Test Customer",
            "phone": "+351 912 345 678"}
    assert "which Dacia model" in run_tool("book_slot", {**args, "car": "Dacia"})["error"]
    assert "make we know" in run_tool("book_slot", {**args, "car": "Spaceship 3000"})["error"]
    assert run_tool("book_slot", {**args, "car": "vw polo"})["proposal"]["car"] == "Volkswagen Polo"
    with pytest.raises(ValidationError):
        BookSlot.model_validate({**args, "start": "2030-01-07T09:00", "service": "oil_change", "car": "Golf"})
