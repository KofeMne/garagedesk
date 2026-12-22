"""The admin's statistics. Run with:  uv run pytest"""
from datetime import date

from garagedesk import stats

SHOP = {"open_days": [0, 1, 2, 3, 4], "opens": "08:30", "closes": "18:00", "lunch": ["12:30", "13:30"],
        "slot_minutes": 30, "mechanics": ["Mechanic 1", "Mechanic 2"], "lifts": ["Lift 1"],
        "closed_days": [{"date": "01-08", "name": "A holiday"}]}
MONDAY = date(2030, 1, 7)


def booking(day, start, end, mechanic="Mechanic 1", lift="Lift 1", status="confirmed", **more):
    return {"start": f"{day}T{start}", "end": f"{day}T{end}", "mechanic": mechanic, "lift": lift,
            "status": status, "service": "oil_change", "service_name": "Oil change", "price_eur": 65, **more}


def test_a_working_day_has_its_hours_without_lunch():
    assert stats.working_minutes(SHOP, MONDAY) == 510            # 08:30-18:00 is 9.5 h, minus 1 h lunch
    assert stats.working_minutes(SHOP, date(2030, 1, 6)) == 0    # Sunday
    assert stats.working_minutes(SHOP, date(2030, 1, 8)) == 0    # a holiday


def test_day_load_counts_booked_time_against_the_mechanics_and_lifts():
    bookings = [booking("2030-01-07", "08:30", "12:30"),                          # 4 h with a lift
                booking("2030-01-07", "13:30", "17:45", "Mechanic 2", None),      # 4.25 h, no lift
                booking("2030-01-07", "09:00", "10:00", status="cancelled")]      # holds nothing
    monday, wednesday = stats.day_load(SHOP, bookings, MONDAY, days=2)
    assert wednesday["day"] == date(2030, 1, 9)                  # Tuesday 8 is a holiday: left out
    assert monday["jobs"] == 2 and monday["booked_hours"] == 8.2
    assert monday["load"] == round(100 * 495 / 1020)              # of 2 mechanics x 510 min
    assert monday["lift_load"] == round(100 * 240 / 510)          # of 1 lift
    assert wednesday["load"] == 0


def test_mechanic_hours_lists_every_mechanic():
    bookings = [booking("2030-01-07", "08:30", "10:00"), booking("2030-01-20", "08:30", "10:00", "Mechanic 2")]
    assert stats.mechanic_hours(SHOP, bookings, MONDAY, days=7) == {"Mechanic 1": 1.5, "Mechanic 2": 0.0}


def test_services_no_shows_and_revenue():
    bookings = [booking("2030-01-07", "08:30", "09:30", status="done"),
                booking("2030-01-07", "10:00", "11:00", status="done"),
                booking("2030-01-08", "08:30", "09:30", status="missed"),
                booking("2030-01-09", "08:30", "09:30", status="cancelled", service_name="Battery")]
    assert stats.service_counts(bookings, MONDAY) == [("Oil change", 3)]           # cancelled left out
    assert stats.no_shows(bookings, MONDAY, date(2030, 1, 10)) == {"done": 2, "missed": 1, "rate": 33}
    assert stats.no_shows([], MONDAY, date(2030, 1, 10))["rate"] is None
    assert stats.revenue(bookings, MONDAY, date(2030, 1, 10)) == 130
