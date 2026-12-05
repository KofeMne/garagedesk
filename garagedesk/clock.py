"""The shop's clock: what time it is in the workshop, wherever the app runs.

The server may be in another time zone (Streamlit Cloud runs in UTC, an hour
behind Lisbon in summer), so `datetime.now()` there would offer times that have
already passed in Lisbon, or hide free ones. Every "now" and "today" in the app
comes from here. Times are returned without tzinfo, like every time we store
("2026-12-09T09:00" in data/bookings.json), so they compare with stored times.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

import config


def now():
    """The current time in the shop's time zone (config.TIMEZONE), without tzinfo."""
    return datetime.now(ZoneInfo(config.TIMEZONE)).replace(tzinfo=None, microsecond=0)


def today():
    return now().date()
