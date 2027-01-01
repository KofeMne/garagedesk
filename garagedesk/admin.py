"""What the workshop's admin can see and do. The admin page only shows these and passes the clicks.

Status changes follow docs/DATA.md:
pending -> confirmed or cancelled; confirmed -> done, missed or cancelled.
"""
import hmac
from datetime import timedelta

from pydantic import ValidationError

import config
from garagedesk import clock, scheduling, store
from garagedesk.schemas import BookSlot, same_phone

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


def customer_history(phone):
    """Every booking made with this phone, oldest first: all the customer's cars together."""
    return sorted((b for b in store.load_bookings() if b.get("phone") and same_phone(phone, b["phone"])),
                  key=lambda b: b["start"])


def free_times(service_id, day):
    """Start times on `day` at which the service can be done: what the admin may choose from."""
    service = store.find_service(service_id)
    if service is None:
        return []
    return scheduling.free_starts(store.load_shop(), day, service["minutes"], service["needs_lift"],
                                  store.load_bookings())


def first_free_day(service_id):
    """The first day the service can be done, for the admin's form to open on; today if none is found."""
    service = store.find_service(service_id)
    days = scheduling.next_free_days(store.load_shop(), clock.today(), service["minutes"], service["needs_lift"],
                                     store.load_bookings(), count=1) if service else []
    return days[0][0] if days else clock.today()


def add_booking(**fields):
    """A booking the admin enters, e.g. after a phone call. The same checks as a booking from the chat
    (BookSlot: the phone, the service; scheduling: a mechanic and a lift free for the whole job, checked
    now), but confirmed at once: the admin took it. Returns (booking or None, message for the admin)."""
    for field, label in (("customer_name", "customer's name"), ("car", "car")):
        if not (fields.get(field) or "").strip():
            return None, f"Fill in the {label}."
    try:
        args = BookSlot.model_validate(fields)
    except ValidationError as error:
        problem = error.errors()[0]
        field = ".".join(str(part) for part in problem["loc"]).replace("_", " ") or "booking"
        return None, f"Check the {field}: {problem['msg'].removeprefix('Value error, ')}."
    service = store.find_service(args.service)
    if service is None:
        return None, f"There is no service {args.service}."
    end = args.start + timedelta(minutes=service["minutes"])
    with store.LOCK:  # from the check to the save, nobody else can take the slot
        resources = scheduling.resources_at(store.load_shop(), args.start, service["minutes"],
                                            service["needs_lift"], store.load_bookings())
        if resources is None:
            return None, f"{args.start:%a %d %b %H:%M} is no longer free for {service['name']}. Choose another time."
        booking = store.add_booking({**args.model_dump(), "service_name": service["name"],
                                     "price_eur": service["price_eur"], "end": end, **resources}, status="confirmed")
    return booking, f"{booking['reference']} booked and confirmed: {service['name']}, {args.start:%a %d %b %H:%M}."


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
