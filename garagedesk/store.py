"""Where the shop data and the bookings are kept.

For now this is two JSON files in data/. The rest of the code only calls the
functions below, so this file is the only one that changes when we move to a
database.
"""
import json

import config


def load_shop():
    return json.loads(config.SHOP_FILE.read_text(encoding="utf-8"))


def find_service(service_id):
    return next((s for s in load_shop()["services"] if s["id"] == service_id), None)


def load_bookings():
    if not config.BOOKINGS_FILE.exists():
        return []
    return json.loads(config.BOOKINGS_FILE.read_text(encoding="utf-8"))


def save_bookings(bookings):
    config.BOOKINGS_FILE.write_text(json.dumps(bookings, indent=2), encoding="utf-8")


def add_booking(booking):
    """Store a new booking and give it a reference like GD-0007."""
    bookings = load_bookings()
    booking = {"reference": f"GD-{len(bookings) + 1:04d}", "status": "confirmed", **booking}
    save_bookings(bookings + [booking])
    return booking


def find_booking(reference):
    return next((b for b in load_bookings() if b["reference"] == reference.strip().upper()), None)


def cancel_booking(reference):
    bookings = load_bookings()
    for b in bookings:
        if b["reference"] == reference.strip().upper():
            b["status"] = "cancelled"
    save_bookings(bookings)
