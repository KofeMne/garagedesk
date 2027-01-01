"""When a job can start.

Plain functions over plain data: no files, no model. That keeps the rules easy
to test (tests/test_scheduling.py).

The rules:
- the shop works on its open days, between opening and closing time, and not on its closed days
  (public holidays in shop.json: "MM-DD" every year, "YYYY-MM-DD" once, for holidays that move with Easter);
- no job runs over the lunch break;
- a job needs one mechanic for the whole job, and one lift for the whole job if
  the service needs a lift; of those free, it goes to the one with the fewest booked
  hours that day, so the work is shared out (ties: the first in the list);
- cancelled bookings do not hold anything.
"""
from datetime import date, datetime, time, timedelta

from garagedesk import clock


def at(day, hhmm):
    """date + "HH:MM" -> datetime."""
    return datetime.combine(day, time.fromisoformat(hhmm))


def overlaps(start_a, end_a, start_b, end_b):
    return start_a < end_b and start_b < end_a


def closed_day(shop, day):
    """The name of the holiday if the shop is closed on `day`, else None."""
    for closed in shop.get("closed_days", []):
        if closed["date"] in (f"{day:%m-%d}", day.isoformat()):
            return closed["name"]
    return None


def within_hours(shop, start, end):
    """True if the job fits inside one working day and does not touch lunch."""
    day = start.date()
    if day.weekday() not in shop["open_days"] or end.date() != day or closed_day(shop, day):
        return False
    if start < at(day, shop["opens"]) or end > at(day, shop["closes"]):
        return False
    lunch_start, lunch_end = (at(day, t) for t in shop["lunch"])
    return not overlaps(start, end, lunch_start, lunch_end)


def pick_resources(shop, start, minutes, needs_lift, bookings):
    """A free mechanic (and lift, if needed) for the whole job, or None."""
    end = start + timedelta(minutes=minutes)
    if not within_hours(shop, start, end):
        return None

    busy_mechanics, busy_lifts = set(), set()
    for b in bookings:
        if b["status"] == "cancelled":
            continue
        if overlaps(start, end, datetime.fromisoformat(b["start"]), datetime.fromisoformat(b["end"])):
            busy_mechanics.add(b["mechanic"])
            busy_lifts.add(b["lift"])

    booked = _booked_minutes(bookings, start.date())
    mechanic = _least_booked([m for m in shop["mechanics"] if m not in busy_mechanics], booked)
    lift = _least_booked([l for l in shop["lifts"] if l not in busy_lifts], booked) if needs_lift else None
    if mechanic is None or (needs_lift and lift is None):
        return None
    return {"mechanic": mechanic, "lift": lift}


def _booked_minutes(bookings, day):
    """Minutes booked on `day` for each mechanic and each lift (cancelled bookings hold nothing)."""
    minutes = {}
    for b in bookings:
        if b["status"] == "cancelled" or b["start"][:10] != day.isoformat():
            continue
        length = (datetime.fromisoformat(b["end"]) - datetime.fromisoformat(b["start"])).total_seconds() / 60
        for resource in (b["mechanic"], b.get("lift")):
            if resource:
                minutes[resource] = minutes.get(resource, 0) + length
    return minutes


def _least_booked(free, booked):
    """Of the free mechanics (or lifts), the one with the fewest booked minutes; ties go to the first listed."""
    return min(free, key=lambda r: booked.get(r, 0), default=None)


def free_starts(shop, day, minutes, needs_lift, bookings, now=None):
    """Every start time on `day` (one per slot) at which the job can be done."""
    now = now or clock.now()
    step = timedelta(minutes=shop["slot_minutes"])
    start, closes = at(day, shop["opens"]), at(day, shop["closes"])
    found = []
    while start < closes:
        if start > now and pick_resources(shop, start, minutes, needs_lift, bookings):
            found.append(start)
        start += step
    return found


def resources_at(shop, start, minutes, needs_lift, bookings, now=None):
    """The mechanic and lift for a booking at `start`, or None if we would not offer that time: it is taken,
    already past, outside the opening hours, or not on a slot (09:07)."""
    if start not in free_starts(shop, start.date(), minutes, needs_lift, bookings, now=now):
        return None
    return pick_resources(shop, start, minutes, needs_lift, bookings)


def next_free_days(shop, from_day, minutes, needs_lift, bookings, count=5, horizon_days=60, now=None):
    """The first `count` days from `from_day` on which the job can start, each with its start times:
    [(date, [datetime, ...]), ...]. Looks at most `horizon_days` ahead, so a full calendar ends the search."""
    found = []
    for offset in range(horizon_days):
        day = from_day + timedelta(days=offset)
        starts = free_starts(shop, day, minutes, needs_lift, bookings, now=now)
        if starts:
            found.append((day, starts))
            if len(found) == count:
                break
    return found

