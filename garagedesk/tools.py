"""What the model may call, and the only place those calls run.

book_slot and cancel_booking never change anything themselves. They check the
request and return a proposal. The app shows the proposal with a button, and
only the user's click writes the booking (app.py). Nothing the model writes can
skip that step.
"""
import json
import time
from datetime import timedelta

from pydantic import ValidationError

from garagedesk import docs_qa, scheduling, store
from garagedesk.logs import fields, log
from garagedesk.schemas import (BookSlot, CancelBooking, CheckAvailability, FindBooking, GetServicePrice,
                                SearchShopDocs)


def unknown_service(service_id):
    ids = ", ".join(s["id"] for s in store.load_shop()["services"])
    return {"error": f"There is no service '{service_id}'. The services are: {ids}."}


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
    starts = scheduling.free_starts(store.load_shop(), args.day, service["minutes"],
                                    service["needs_lift"], store.load_bookings())
    if not starts:
        return {"day": str(args.day), "free_starts": [],
                "note": "Nothing free that day (closed, full or already past). Offer another day."}
    return {"day": str(args.day), "service": service["name"], "minutes": service["minutes"],
            "free_starts": [s.strftime("%H:%M") for s in starts]}


def book_slot(args):
    service = store.find_service(args.service)
    if service is None:
        return unknown_service(args.service)
    resources = scheduling.pick_resources(store.load_shop(), args.start, service["minutes"],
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


def find_booking(args):
    """Read only: show a booking, change nothing."""
    booking = store.find_booking(args.reference)
    if booking is None:
        return {"error": f"No booking with reference {args.reference}."}
    return {"booking": booking}


def cancel_booking(args):
    booking = store.find_booking(args.reference)
    if booking is None or booking["status"] == "cancelled":
        return {"error": f"No active booking with reference {args.reference}."}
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
                           "Free start times on one day for one service."),
    "book_slot": (BookSlot, book_slot,
                  "Prepare a booking. The user still has to confirm it with a button."),
    "find_booking": (FindBooking, find_booking,
                     "Look up a booking by its reference and show its details. Changes nothing."),
    "cancel_booking": (CancelBooking, cancel_booking,
                       "Prepare the cancellation of a booking. The user still has to confirm it."),
    "search_shop_docs": (SearchShopDocs, search_shop_docs,
                         "Find the parts of the shop's documents (price list, FAQ, warranty, cancellation rules) "
                         "that answer a question. Changes nothing."),
}

DECLARATIONS = [
    {"type": "function", "name": name, "description": description, "parameters": model.model_json_schema()}
    for name, (model, _, description) in TOOLS.items()
]


def run_tool(name, arguments):
    """Run one call the model asked for. Every failure comes back as a result, nothing raises.
    Each call is logged on one line (tool, time, outcome); the arguments are not, they can hold personal data."""
    start = time.perf_counter()
    result = _run(name, arguments)
    ms = round((time.perf_counter() - start) * 1000)
    if "error" in result:
        log.warning("tool %s", fields(tool=name, ms=ms, error=result["error"][:120]))
    else:
        log.info("tool %s", fields(tool=name, ms=ms, **summary(name, result)))
    return result


def summary(name, result):
    """A few fields that say what a tool found, without personal data."""
    if name == "search_shop_docs":
        sections = result.get("sections", [])
        return {"sections": ",".join(s["id"] for s in sections) or "none",
                "top_score": sections[0]["score"] if sections else 0}
    if result.get("needs_confirmation"):
        return {"proposal": True}
    return {}


def _run(name, arguments):
    if name not in TOOLS:
        return {"error": f"There is no tool called {name}. The tools are: {', '.join(TOOLS)}."}
    model, function, _ = TOOLS[name]
    try:
        args = model.model_validate(arguments)
    except ValidationError as error:
        problem = error.errors()[0]
        field = ".".join(str(part) for part in problem["loc"]) or "arguments"
        return {"error": f"Invalid {field}: {problem['msg']}. Fix it and call again."}
    try:
        result = function(args)
    except Exception as error:
        log.exception("tool crashed %s", fields(tool=name))
        return {"error": f"{name} failed: {error}"}
    return json.loads(json.dumps(result, default=str))
