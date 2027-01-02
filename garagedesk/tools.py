"""What the model may call, and the only place those calls run.

book_slot and cancel_booking never change anything themselves. They check the
request and return a proposal. The app shows the proposal with a button, and
only the user's click writes the booking (bookings.py). Nothing the model writes can
skip that step.

The shape is the one of the course's tools.py (Week 5): a table of tools, one run_tool(),
and failures that go back to the model as a result. There a tool that deletes data calls
confirm() and waits; a web page cannot wait, so here the question is the Confirm button.
"""
import json
import time
from datetime import timedelta

from pydantic import ValidationError

from garagedesk import clock, docs_qa, scheduling, store, tracing
from garagedesk.logs import fields, log
from garagedesk.schemas import (OPEN_STATUSES, BookSlot, CancelBooking, CheckAvailability, FindBooking, GetServicePrice,
                                SearchShopDocs, same_phone)

ADMIN_ONLY = ("admin_note", "admin_summary")  # booking fields the customer's assistant never gets


def unknown_service(service_id):
    known_ids = ", ".join(service["id"] for service in store.load_shop()["services"])
    return {"error": f"There is no service '{service_id}'. The services are: {known_ids}."}


def get_service_price(args):
    services = store.load_shop()["services"]
    if args.service is None:
        return {"services": services}
    service = store.find_service(args.service)
    return {"service": service} if service else unknown_service(args.service)


def check_availability(args):
    service = store.find_service(args.service)
    if service is None:
        return unknown_service(args.service)
    shop = store.load_shop()
    first_day = max(args.day or clock.today(), clock.today())  # never a day in the past
    days = scheduling.next_free_days(shop, first_day, service["minutes"], service["needs_lift"],
                                     store.load_bookings())
    if not days:
        return {"free_days": [], "note": "Nothing free in the next weeks. Suggest calling the workshop."}
    free_days = []
    for day, starts in days:
        times = [start.strftime("%H:%M") for start in starts]
        free_days.append({"day": str(day), "weekday": f"{day:%A}", "free_starts": times})
    result = {"service": service["name"], "minutes": service["minutes"], "free_days": free_days,
              "how_to_answer": "Offer the first day and a few of its times. The app shows the other days "
                               "in a table under your answer: do not list them, you may mention the table."}
    first_free_day, _ = days[0]
    if args.day and first_free_day != args.day:
        holiday = scheduling.closed_day(shop, args.day)
        reason = f"the workshop is closed for {holiday}" if holiday else "closed, full or already past"
        result["note"] = f"Nothing free on {args.day} ({reason}); the first day is the next free one."
    return result


def book_slot(args):
    if not args.customer_name.strip():
        return {"error": "The customer's name is missing. Ask the customer for it."}
    service = store.find_service(args.service)
    if service is None:
        return unknown_service(args.service)
    resources = scheduling.resources_at(store.load_shop(), args.start, service["minutes"],
                                        service["needs_lift"], store.load_bookings())
    if resources is None:
        return {"error": f"{args.start:%Y-%m-%d %H:%M} is not free for {service['name']}. "
                         "Call check_availability and offer one of its times."}
    end = args.start + timedelta(minutes=service["minutes"])
    proposal = {"action": "book", "service": service["id"], "service_name": service["name"],
                "price_eur": service["price_eur"], "start": args.start.isoformat(timespec="minutes"),
                "end": end.isoformat(timespec="minutes"), "customer_name": args.customer_name,
                "phone": args.phone, "car": args.car, "plate": args.plate, "problem": args.problem,
                "urgency": args.urgency, **resources}
    return {"needs_confirmation": True, "proposal": proposal,
            "what_to_do": "Not booked yet. A Confirm button is now shown to the user. "
                          "Summarise the booking and ask them to press it."}


def own_booking(args):
    """The booking, only if the phone matches the one it was made with. References are easy to guess
    (GD-0001, GD-0002...), so the reference alone never shows a customer's name or phone.
    A wrong reference and a wrong phone get the same answer: it says nothing about who booked what.
    What the workshop wrote for itself (the admin's note and summary) is left out."""
    booking = store.find_booking(args.reference)
    if booking is None or not booking.get("phone") or not same_phone(args.phone, booking["phone"]):
        return None, {"error": f"No booking {args.reference} with this phone number. Ask the customer to check "
                               "the reference and the phone they gave when booking. Do not say which one is wrong."}
    return {key: value for key, value in booking.items() if key not in ADMIN_ONLY}, None


def find_booking(args):
    """Read only: show a booking, change nothing."""
    booking, error = own_booking(args)
    if error:
        return error
    return {"booking": booking}


def cancel_booking(args):
    booking, error = own_booking(args)
    if error:
        return error
    if booking["status"] not in OPEN_STATUSES:
        return {"error": f"Booking {booking['reference']} is {booking['status']}: only a pending or confirmed "
                         "booking can be cancelled."}
    return {"needs_confirmation": True, "proposal": {"action": "cancel", **booking},
            "what_to_do": "Not cancelled yet. A Confirm button is now shown to the user. Ask them to press it."}


def search_shop_docs(args):
    """Read only: the sections of shop_docs/ that best answer the question (docs_qa.py)."""
    sections = docs_qa.search(args.question)
    if not sections:
        return {"sections": [],
                "note": "No shop document answers this. Say you are not sure and suggest calling the workshop."}
    return {"sections": sections,
            "how_to_answer": "Answer only from these sections and name the document you used. "
                             "If they do not answer the question, say so."}


# name: (argument model, function, description)
TOOLS = {
    "get_service_price": (GetServicePrice, get_service_price,
                          "Price, duration and typical symptoms of one service, or of all services."),
    "check_availability": (CheckAvailability, check_availability,
                           "The first five days with free start times for one service, from the day the "
                           "customer wants (or today)."),
    "book_slot": (BookSlot, book_slot,
                  "Prepare a booking. The user still has to confirm it with a button."),
    "find_booking": (FindBooking, find_booking,
                     "Look up a booking by its reference and the customer's phone, and show its details. "
                     "Changes nothing."),
    "cancel_booking": (CancelBooking, cancel_booking,
                       "Prepare the cancellation of a booking, by its reference and the customer's phone. "
                       "The user still has to confirm it."),
    "search_shop_docs": (SearchShopDocs, search_shop_docs,
                         "Find the parts of the shop's documents (price list, FAQ, warranty, cancellation rules) "
                         "that answer a question. Changes nothing."),
}

DECLARATIONS = [
    {"type": "function", "name": name, "description": description, "parameters": model.model_json_schema()}
    for name, (model, _, description) in TOOLS.items()
]


def run_tool(name, arguments):
    """Run one call the model asked for. Every failure comes back as a result, nothing raises
    (Week 5, Session 1, section 4).
    Each call is logged on one line (tool, time, outcome) and recorded in Langfuse (tracing.py).
    The arguments and the error text are in neither: both can hold what the customer wrote."""
    known_name = name if name in TOOLS else "unknown"  # a made-up name could hold anything
    started = time.perf_counter()
    with tracing.observe(known_name, "tool") as trace:
        result = check_and_run(name, arguments)
        if "error" in result:
            trace.update(level="ERROR", status_message="the tool returned an error")
        else:
            trace["metadata"] = log_fields(name, result)
    ms = round((time.perf_counter() - started) * 1000)
    if "error" in result:
        log.warning("tool failed %s", fields(tool=known_name, ms=ms))
    else:
        log.info("tool %s", fields(tool=name, ms=ms, **log_fields(name, result)))
    return result


def log_fields(name, result):
    """A few fields that say what a tool found, without personal data."""
    if name == "search_shop_docs":
        sections = result.get("sections", [])
        return {"sections": ",".join(section["id"] for section in sections) or "none",
                "top_score": sections[0]["score"] if sections else 0}
    if result.get("needs_confirmation"):
        return {"proposal": True}
    return {}


def check_and_run(name, arguments):
    """The tool's result, or {"error": ...} for an unknown name, wrong arguments or a crash."""
    if name not in TOOLS:
        return {"error": f"There is no tool called {name}. The tools are: {', '.join(TOOLS)}."}
    model, function, _ = TOOLS[name]
    try:
        args = model.model_validate(arguments)
    except ValidationError as error:
        problem = error.errors()[0]
        field = ".".join(str(part) for part in problem["loc"]) or "arguments"
        log.warning("tool arguments %s", fields(tool=name, invalid=field))
        return {"error": f"Invalid {field}: {problem['msg']}. Fix it and call again."}
    try:
        result = function(args)
    except Exception as error:
        log.exception("tool crashed %s", fields(tool=name))
        return {"error": f"{name} failed: {error}"}
    return json.loads(json.dumps(result, default=str))
