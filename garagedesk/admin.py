"""What the workshop's admin can see and do. The admin page only shows these and passes the clicks.

Status changes follow docs/DATA.md:
pending -> confirmed or cancelled; confirmed -> done, missed or cancelled.
"""
import hmac
import config
from garagedesk import clock, store
from garagedesk.schemas import phone_key

NEXT_STATUS = {"pending": ("confirmed", "cancelled"),
               "confirmed": ("done", "missed", "cancelled")}
URGENCY_ORDER = {"urgent": 0, "soon": 1, "routine": 2}


def password_set():
    return bool(config.ADMIN_PASSWORD)


def password_ok(given):
    """Constant-time comparison, so the time a wrong guess takes says nothing about the password."""
    return password_set() and hmac.compare_digest(given.encode(), config.ADMIN_PASSWORD.encode())


def plate_key(plate):
    """'00-gd-01', '00 GD 01' and '00GD01' are the same car."""
    return "".join(ch for ch in (plate or "").upper() if ch.isalnum())


def requests():
    """New requests the shop has not answered: the most urgent first, then the soonest."""
    pending = [b for b in store.load_bookings() if b["status"] == "pending"]
    return sorted(pending, key=lambda b: (URGENCY_ORDER.get(b.get("urgency"), 3), b["start"]))


def upcoming():
    """Confirmed jobs, soonest first."""
    return sorted((b for b in store.load_bookings() if b["status"] == "confirmed"), key=lambda b: b["start"])


def plates():
    """Every plate we have seen, as written in its latest booking."""
    seen = {}
    for b in sorted(store.load_bookings(), key=lambda b: b["start"]):
        if b.get("plate"):
            seen[plate_key(b["plate"])] = b["plate"]
    return sorted(seen.values())


def history(plate):
    """A car's repair history: every booking with its plate, oldest first."""
    key = plate_key(plate)
    return sorted((b for b in store.load_bookings() if key and plate_key(b.get("plate")) == key),
                  key=lambda b: b["start"])


def same_phone(typed, stored):
    """True if `typed` is the phone in a booking, however either is written. The admin may leave out
    the country code: '913 788 184' finds '+351 913 788 184'. At least 9 digits, so a few digits
    never match many customers."""
    typed_digits, stored_digits = phone_key(typed).lstrip("+"), phone_key(stored).lstrip("+")
    return len(typed_digits) >= 9 and stored_digits.endswith(typed_digits)


def customer_history(phone):
    """Every booking made with this phone, oldest first: all the customer's cars together."""
    return sorted((b for b in store.load_bookings() if b.get("phone") and same_phone(phone, b["phone"])),
                  key=lambda b: b["start"])


def counts(today=None):
    today = (today or clock.today()).isoformat()
    bookings = store.load_bookings()
    return {"pending": sum(b["status"] == "pending" for b in bookings),
            "urgent": sum(b["status"] in ("pending", "confirmed") and b.get("urgency") == "urgent" for b in bookings),
            "today": sum(b["status"] in ("pending", "confirmed") and b["start"].startswith(today) for b in bookings)}


def change_status(reference, status, note=None):
    """Move a booking to `status` if that step is allowed. Returns a message for the admin."""
    booking = store.find_booking(reference)
    if booking is None:
        return f"There is no booking {reference}."
    if status not in NEXT_STATUS.get(booking["status"], ()):
        return f"{reference} is {booking['status']}: it cannot become {status}."
    fields = {"status": status}
    if note and note.strip():
        fields["admin_note"] = note.strip()
    store.update_booking(reference, **fields)
    return f"{reference} is now {status}."
