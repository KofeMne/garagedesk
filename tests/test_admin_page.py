"""The admin page, run by Streamlit's AppTest: no browser, no model. Run with:  uv run pytest"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import config
from garagedesk import store

PAGE = str(Path(__file__).resolve().parents[1] / "pages" / "admin.py")
DEMO = config.ROOT / "data" / "demo_bookings.json"


@pytest.fixture
def page(tmp_path, monkeypatch):
    """The admin page with the demo bookings, logged in."""
    path = tmp_path / "bookings.json"
    path.write_text(DEMO.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(config, "BOOKINGS_FILE", path)
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "test-password")
    at = AppTest.from_file(PAGE, default_timeout=30).run()
    at.text_input[0].set_value("test-password")
    at.button[0].click().run()          # the form's Log in button
    return at


def test_a_wrong_password_shows_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "test-password")
    at = AppTest.from_file(PAGE, default_timeout=30).run()
    at.text_input[0].set_value("guess")
    at.button[0].click().run()
    assert at.error[0].value == "Wrong password."
    assert not at.metric


def test_confirm_on_the_page_confirms_the_booking(page):
    assert page.metric[0].value == "1"                      # one new request: GD-0003
    page.button(key="ok_GD-0003").click().run()
    assert store.find_booking("GD-0003")["status"] == "confirmed"
    assert page.metric[0].value == "0"


def test_the_page_is_closed_without_a_password(monkeypatch):
    monkeypatch.setattr(config, "ADMIN_PASSWORD", "")
    at = AppTest.from_file(PAGE, default_timeout=30).run()
    assert "closed" in at.warning[0].value
    assert not at.text_input


def test_history_by_phone_on_the_page(page):
    page.radio[0].set_value("Phone").run()
    [phone] = [t for t in page.text_input if t.label == "Customer's phone"]
    phone.set_value("900 000 001").run()                   # the demo customer, without +351
    [summary] = [m.value for m in page.markdown if "visit(s)" in m.value]
    assert "Ana Demo" in summary and "3 visit(s)" in summary and "1 car(s)" in summary


def test_add_booking_works_after_a_search_by_phone(page):
    """The history tab once reused the name `cars`, which broke the dialog's list of makes."""
    page.radio[0].set_value("Phone").run()
    [phone] = [t for t in page.text_input if t.label == "Customer's phone"]
    phone.set_value("900 000 001").run()
    [plus] = [b for b in page.button if b.label == "Add booking" and b.key != "nb_add"]
    plus.click().run()
    page.selectbox(key="nb_make").set_value("Renault").run()    # reruns only the dialog
    assert not page.exception
    assert "Clio" in page.selectbox(key="nb_model").options


def test_all_bookings_shows_the_phone(page):
    table = page.dataframe[0].value
    assert "phone" in table.columns
    assert table["phone"].iloc[0] == "+351 900 000 001"


def test_the_admin_adds_a_booking_in_a_dialog(page, monkeypatch):
    from datetime import date, datetime
    from garagedesk import clock
    monkeypatch.setattr(clock, "now", lambda: datetime(2030, 1, 1, 7, 0))
    assert "nb_name" not in [t.key for t in page.text_input]  # no form until the button is pressed
    [plus] = [b for b in page.button if b.label == "Add booking" and b.key != "nb_add"]
    plus.click().run()                                       # opens the dialog
    page.date_input(key="nb_day").set_value(date(2030, 1, 7)).run()
    page.session_state["nb_time"] = "09:00"
    page.text_input(key="nb_name").set_value("Rui Demo")
    page.text_input(key="nb_phone").set_value("12345")      # a wrong phone first
    page.selectbox(key="nb_make").set_value("Renault").run()
    assert "Clio" in page.selectbox(key="nb_model").options            # the models of that make
    page.selectbox(key="nb_model").set_value("Clio").run()
    page.button(key="nb_add").click().run()
    assert "phone" in page.error[0].value                    # the dialog says what is wrong
    assert store.find_booking("GD-0004") is None
    page.text_input(key="nb_phone").set_value("+351 912 345 678").run()
    page.button(key="nb_add").click().run()
    booking = store.find_booking("GD-0004")
    assert booking["status"] == "confirmed" and booking["start"] == "2030-01-07T09:00"
    assert booking["customer_name"] == "Rui Demo" and booking["phone"] == "+351912345678"
    assert booking["car"] == "Renault Clio"
    assert "nb_name" not in [t.key for t in page.text_input]  # the dialog is closed
    assert page.success[0].value.startswith("GD-0004 booked and confirmed")   # a green message


def test_the_green_message_goes_away_after_a_few_seconds(page):
    import time
    page.session_state["added_message"] = ("GD-0009 booked and confirmed.", time.time())
    page.run()
    assert page.success[0].value == "GD-0009 booked and confirmed."
    page.session_state["added_message"] = ("GD-0009 booked and confirmed.", time.time() - 10)   # 10 s later
    page.run()
    assert not page.success
    assert "added_message" not in page.session_state


def test_the_statistics_tab_shows_its_numbers_and_charts(page):
    labels = [m.label for m in page.metric]
    assert "Booked, next 5 days" in labels and "No-shows, 90 days" in labels
    assert any(h.value == "Workload, next 14 working days" for h in page.subheader)
