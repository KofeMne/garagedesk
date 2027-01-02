"""What happens when the customer presses Confirm or Cancel on a proposal in the chat.

The model only proposes (tools.py); this is the one place where a booking from the chat is written or
cancelled, and only after the customer's click. Everything is checked again here, because minutes can
pass between the proposal and the click. The course asks the user first too, before a tool deletes
anything (Week 5, Session 2, exercise 4). The chat page shows `text` and passes `note` to the agent.
"""
from dataclasses import dataclass
from datetime import datetime

from garagedesk import scheduling, store, summary
from garagedesk.schemas import OPEN_STATUSES


@dataclass
class Result:
    text: str                      # what the chat tells the customer
    note: str                      # what the agent reads in front of the customer's next message
    reference: str | None = None
    status: str | None = None      # the booking's new status; None if nothing was changed


def confirm(proposal):
    """The customer pressed Confirm: do what the proposal says, if it is still possible."""
    with store.LOCK:  # from the check to the save, nobody else can take the slot
        if proposal["action"] == "cancel":
            return cancel(proposal)
        return book(proposal)


def decline():
    """The customer pressed Cancel: nothing to do but tell the agent."""
    return Result("OK, nothing was changed.",
                  "The customer pressed Cancel on the proposal. Nothing was changed.")


def cancel(proposal):
    # Check again: the workshop may have finished or cancelled it since the model proposed it.
    reference = proposal["reference"]
    booking = store.find_booking(reference)
    if booking is None or booking["status"] not in OPEN_STATUSES:
        status = booking["status"] if booking else "gone"
        return Result(f"Booking {reference} is {status} now, so it was not cancelled.",
                      f"The customer pressed Confirm, but booking {reference} is {status}.")
    store.cancel_booking(reference)
    return Result(f"Booking {reference} is cancelled.",
                  f"The customer confirmed: booking {reference} was cancelled.",
                  reference=reference, status="cancelled")


def book(proposal):
    # Check again: since the model proposed it, the slot may have been taken or its time may have passed.
    start = datetime.fromisoformat(proposal["start"])
    service = store.find_service(proposal["service"])
    resources = scheduling.resources_at(store.load_shop(), start, service["minutes"],
                                        service["needs_lift"], store.load_bookings())
    if resources is None:
        return Result("Sorry, that time is no longer free. Please ask for another time.",
                      "The customer pressed Confirm but that time is no longer free. Offer other times.")
    # The mechanic and lift free now, not the ones free when the model proposed the slot.
    booking = store.add_booking({**proposal, **resources})
    reference = booking["reference"]
    return Result(f"Request sent! Your reference is **{reference}**: {proposal['service_name']}, "
                  f"{start:%A %d %B at %H:%M}, {proposal['price_eur']} EUR. The workshop will confirm it shortly.",
                  f"The customer confirmed: booking {reference} was made and is pending until the workshop "
                  "confirms it.", reference=reference, status="pending")


def add_summary(reference):
    """Add Gemini's one-line summary to a new booking, for the admin. The chat page calls this after it has
    shown the customer their reference: the call takes a second or more, and the customer need not wait."""
    booking = store.find_booking(reference)
    if booking is None or booking["admin_summary"]:
        return
    summary_line = summary.write(booking)
    if summary_line:
        store.update_booking(reference, admin_summary=summary_line)
