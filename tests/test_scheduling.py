"""Tests for the booking rules. Run with:  uv run pytest"""
from datetime import date, datetime

from garagedesk.scheduling import closed_day, free_starts, next_free_days, pick_resources, within_hours

SHOP = {
    "open_days": [0, 1, 2, 3, 4],
    "opens": "08:30", "closes": "18:00", "lunch": ["12:30", "13:30"],
    "slot_minutes": 30,
    "mechanics": ["Mechanic 1", "Mechanic 2"],
    "lifts": ["Lift 1"],
}
MONDAY = date(2030, 1, 7)
SUNDAY = date(2030, 1, 6)
BEFORE = datetime(2030, 1, 1)  # "now" for the tests: before every day we test


def booking(start, end, mechanic, lift, status="confirmed"):
    return {"start": f"2030-01-07T{start}", "end": f"2030-01-07T{end}",
            "mechanic": mechanic, "lift": lift, "status": status}


def test_closed_on_sunday():
    assert free_starts(SHOP, SUNDAY, 60, False, [], now=BEFORE) == []


def test_first_and_last_start_of_an_empty_day():
    starts = free_starts(SHOP, MONDAY, 60, False, [], now=BEFORE)
    assert starts[0] == datetime(2030, 1, 7, 8, 30)
    assert starts[-1] == datetime(2030, 1, 7, 17, 0)  # 17:00 + 1h = closing time


def test_job_cannot_run_over_lunch():
    assert not within_hours(SHOP, datetime(2030, 1, 7, 12, 0), datetime(2030, 1, 7, 13, 0))
    starts = free_starts(SHOP, MONDAY, 60, False, [], now=BEFORE)
    assert datetime(2030, 1, 7, 12, 0) not in starts
    assert datetime(2030, 1, 7, 13, 30) in starts


def test_long_job_only_fits_morning_or_afternoon():
    starts = free_starts(SHOP, MONDAY, 240, True, [], now=BEFORE)
    # 4 hours: 8:30-12:30 before lunch, or after lunch starting 13:30 or 14:00 (ends at closing).
    assert starts == [datetime(2030, 1, 7, 8, 30), datetime(2030, 1, 7, 13, 30), datetime(2030, 1, 7, 14, 0)]


def test_busy_lift_blocks_a_lift_job_but_not_a_job_without_lift():
    bookings = [booking("09:00", "10:00", "Mechanic 1", "Lift 1")]
    nine = datetime(2030, 1, 7, 9, 0)
    assert pick_resources(SHOP, nine, 60, True, bookings) is None
    assert pick_resources(SHOP, nine, 60, False, bookings) == {"mechanic": "Mechanic 2", "lift": None}


def test_mechanic_must_be_free_for_the_whole_job():
    # Both mechanics are busy from 10:00, so a 90 minute job cannot start at 9:00.
    bookings = [booking("10:00", "11:00", "Mechanic 1", None), booking("10:00", "11:00", "Mechanic 2", None)]
    assert pick_resources(SHOP, datetime(2030, 1, 7, 9, 0), 90, False, bookings) is None
    assert pick_resources(SHOP, datetime(2030, 1, 7, 9, 0), 60, False, bookings) is not None


def test_cancelled_booking_frees_the_slot():
    bookings = [booking("09:00", "10:00", "Mechanic 1", "Lift 1", status="cancelled")]
    assert pick_resources(SHOP, datetime(2030, 1, 7, 9, 0), 60, True, bookings) is not None


def test_past_times_are_not_offered():
    now = datetime(2030, 1, 7, 15, 0)
    starts = free_starts(SHOP, MONDAY, 60, False, [], now=now)
    assert all(s > now for s in starts)


def test_the_next_free_days_skip_the_weekend():
    days = next_free_days(SHOP, SUNDAY, 60, False, [], now=BEFORE)
    assert [d for d, _ in days] == [date(2030, 1, 7), date(2030, 1, 8), date(2030, 1, 9),
                                    date(2030, 1, 10), date(2030, 1, 11)]          # Monday to Friday
    assert days[0][1][0] == datetime(2030, 1, 7, 8, 30)


def test_a_full_day_is_left_out():
    full = [booking("08:30", "18:00", "Mechanic 1", "Lift 1"), booking("08:30", "18:00", "Mechanic 2", None)]
    days = next_free_days(SHOP, MONDAY, 60, False, full, count=2, now=BEFORE)
    assert [d for d, _ in days] == [date(2030, 1, 8), date(2030, 1, 9)]



HOLIDAYS = {**SHOP, "closed_days": [{"date": "12-25", "name": "Christmas Day"},
                                    {"date": "2030-01-08", "name": "A holiday that moves"}]}


def test_the_shop_is_closed_on_its_holidays_every_year():
    assert closed_day(HOLIDAYS, date(2030, 12, 25)) == "Christmas Day"
    assert closed_day(HOLIDAYS, date(2031, 12, 25)) == "Christmas Day"     # "MM-DD": every year
    assert closed_day(HOLIDAYS, date(2030, 1, 8)) == "A holiday that moves"
    assert closed_day(HOLIDAYS, date(2031, 1, 8)) is None                  # "YYYY-MM-DD": that year only
    assert closed_day(HOLIDAYS, MONDAY) is None
    assert free_starts(HOLIDAYS, date(2030, 12, 25), 60, False, [], now=BEFORE) == []   # a Wednesday


def test_the_next_free_days_skip_a_holiday():
    days = next_free_days(HOLIDAYS, MONDAY, 60, False, [], count=2, now=BEFORE)
    assert [d for d, _ in days] == [date(2030, 1, 7), date(2030, 1, 9)]   # Tuesday 8 is closed


FOUR = {**SHOP, "mechanics": ["Mechanic 1", "Mechanic 2", "Mechanic 3", "Mechanic 4"],
        "lifts": ["Lift 1", "Lift 2", "Lift 3"]}


def test_a_job_goes_to_the_mechanic_with_the_least_work_that_day():
    bookings = [booking("08:30", "12:30", "Mechanic 1", "Lift 1"),     # 4 h
                booking("08:30", "10:30", "Mechanic 2", "Lift 2"),     # 2 h
                booking("08:30", "09:30", "Mechanic 3", None)]         # 1 h, no lift
    picked = pick_resources(FOUR, datetime(2030, 1, 7, 14, 0), 60, True, bookings)
    assert picked == {"mechanic": "Mechanic 4", "lift": "Lift 3"}      # nothing booked yet for either


def test_a_day_of_bookings_is_shared_out():
    bookings = []
    for hour in (8, 9, 10, 11, 13, 14, 15):                            # seven one-hour jobs, one after another
        picked = pick_resources(FOUR, datetime(2030, 1, 7, hour, 30), 60, True, bookings)
        bookings.append(booking(f"{hour:02}:30", f"{hour + 1:02}:30", picked["mechanic"], picked["lift"]))
    per_mechanic = [sum(b["mechanic"] == m for b in bookings) for m in FOUR["mechanics"]]
    assert max(per_mechanic) - min(per_mechanic) <= 1                   # 7 jobs: 2, 2, 2, 1
    assert len({b["lift"] for b in bookings}) == 3                     # every lift used


def test_a_cancelled_booking_does_not_count_as_work():
    bookings = [booking("08:30", "12:30", "Mechanic 1", None, status="cancelled"),
                booking("08:30", "09:30", "Mechanic 2", None)]
    assert pick_resources(SHOP, datetime(2030, 1, 7, 14, 0), 60, False, bookings)["mechanic"] == "Mechanic 1"
