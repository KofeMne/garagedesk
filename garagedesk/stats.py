"""Numbers that help the admin plan the work: how full the coming days are, how the work is spread over
the mechanics, which services people book, and how many customers do not come.

Plain functions over the shop data and the bookings, like scheduling.py: no files, no Streamlit.
"Booked" means pending or confirmed: a pending request already holds its mechanic and lift.
"""
from collections import Counter
from datetime import datetime, timedelta

from garagedesk import scheduling

ACTIVE = ("pending", "confirmed")


def _minutes(b):
    return (datetime.fromisoformat(b["end"]) - datetime.fromisoformat(b["start"])).total_seconds() / 60


def working_minutes(shop, day):
    """Minutes one mechanic works on `day`: opening hours without lunch; 0 on a closed day or holiday."""
    if day.weekday() not in shop["open_days"] or scheduling.closed_day(shop, day):
        return 0
    opens, closes = scheduling.at(day, shop["opens"]), scheduling.at(day, shop["closes"])
    lunch_start, lunch_end = (scheduling.at(day, t) for t in shop["lunch"])
    return ((closes - opens) - (lunch_end - lunch_start)).total_seconds() / 60


def day_load(shop, bookings, start, days=14):
    """The next `days` open days from `start`: how much of the mechanics' and the lifts' time is booked.
    [{"day", "jobs", "booked_hours", "load" (0-100, mechanics), "lift_load" (0-100)}, ...]"""
    rows, day = [], start
    while len(rows) < days and day < start + timedelta(days=days * 3):
        minutes = working_minutes(shop, day)
        if minutes:
            todays = [b for b in bookings if b["status"] in ACTIVE and b["start"][:10] == day.isoformat()]
            booked = sum(_minutes(b) for b in todays)
            lift = sum(_minutes(b) for b in todays if b.get("lift"))
            rows.append({"day": day, "jobs": len(todays), "booked_hours": round(booked / 60, 1),
                         "load": round(100 * booked / (minutes * len(shop["mechanics"]))),
                         "lift_load": round(100 * lift / (minutes * len(shop["lifts"])))})
        day += timedelta(days=1)
    return rows


def mechanic_hours(shop, bookings, start, days=7):
    """Booked hours of each mechanic from `start` for `days` calendar days, every mechanic listed."""
    end = (start + timedelta(days=days)).isoformat()
    hours = {m: 0.0 for m in shop["mechanics"]}
    for b in bookings:
        if b["status"] in ACTIVE and start.isoformat() <= b["start"][:10] < end and b["mechanic"] in hours:
            hours[b["mechanic"]] += _minutes(b) / 60
    return {m: round(h, 1) for m, h in hours.items()}


def service_counts(bookings, since):
    """How often each service was booked from `since` on (cancelled ones left out), most booked first."""
    counts = Counter(b.get("service_name", b["service"]) for b in bookings
                     if b["status"] != "cancelled" and b["start"][:10] >= since.isoformat())
    return counts.most_common()


def no_shows(bookings, since, until):
    """Of the visits due between `since` and `until`: how many were done and how many missed."""
    due = [b for b in bookings if since.isoformat() <= b["start"][:10] < until.isoformat()]
    done = sum(b["status"] == "done" for b in due)
    missed = sum(b["status"] == "missed" for b in due)
    return {"done": done, "missed": missed,
            "rate": round(100 * missed / (done + missed)) if done + missed else None}


def revenue(bookings, since, until):
    """EUR of the jobs done between `since` and `until`, at the price quoted when booked."""
    return round(sum(b.get("price_eur", 0) for b in bookings if b["status"] == "done"
                     and since.isoformat() <= b["start"][:10] < until.isoformat()))
