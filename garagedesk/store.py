"""Where the shop data and the bookings are kept.

For now this is two JSON files in data/. The rest of the code only calls the
functions below, so this file is the only one that changes when we move to a
database.
"""
import json
import threading

import config
from garagedesk import clock
from garagedesk.schemas import Booking

# Streamlit runs each customer in a thread. Whoever holds the lock is the only one reading or writing the
# bookings, so two customers cannot take the same slot or reference. An RLock may be taken again by the
# thread that has it: bookings.confirm() holds it while it calls the functions below.
LOCK = threading.RLock()


def load_shop():
    return json.loads(config.SHOP_FILE.read_text(encoding="utf-8"))


def find_service(service_id):
    return next((s for s in load_shop()["services"] if s["id"] == service_id), None)


def load_bookings():
    with LOCK:
        if not config.BOOKINGS_FILE.exists():
            return []
        return json.loads(config.BOOKINGS_FILE.read_text(encoding="utf-8"))


def save_bookings(bookings):
    with LOCK:
        config.BOOKINGS_FILE.write_text(json.dumps(bookings, indent=2), encoding="utf-8")


def add_booking(fields, status="pending"):
    """Store a new booking and give it a reference like GD-0007. From the chat it is pending until the
    admin confirms it; one the admin enters (a phone call) is confirmed at once.

    The fields are checked against the Booking record (schemas.py); unknown keys are dropped."""
    with LOCK:
        bookings = load_bookings()
        booking = Booking.model_validate({**fields, "reference": f"GD-{len(bookings) + 1:04d}",
                                          "status": status, "created_at": clock.now()})
        record = booking.model_dump(mode="json")
        for key in ("created_at", "start", "end"):  # "2026-12-09T09:00", as everywhere else
            record[key] = getattr(booking, key).isoformat(timespec="minutes")
        save_bookings(bookings + [record])
    return record


def find_booking(reference):
    return next((b for b in load_bookings() if b["reference"] == reference.strip().upper()), None)


def update_booking(reference, **fields):
    """Change some fields of one booking. Returns the changed booking, or None if there is none."""
    with LOCK:
        bookings = load_bookings()
        for b in bookings:
            if b["reference"] == reference.strip().upper():
                b.update(fields)
                save_bookings(bookings)
                return b
    return None


def cancel_booking(reference):
    update_booking(reference, status="cancelled")
