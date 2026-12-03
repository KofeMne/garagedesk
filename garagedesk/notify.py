"""Tell the customer in the chat when the workshop answers their booking.

The chat page remembers the bookings made in it and their last known status,
and asks changes() every few seconds. There is no SMS or e-mail: the customer
sees the news while the chat is open, or asks the assistant about the booking.
"""
from garagedesk import store

# Statuses after which nothing more will happen to a booking.
FINAL = {"done", "cancelled", "missed"}

MESSAGES = {
    "confirmed": "✅ Good news: the workshop **confirmed** booking **{ref}**, {when}. See you then!",
    "cancelled": "❌ The workshop could not take booking **{ref}** ({when}) and cancelled it. "
                 "Ask me for another time, or call the workshop.",
    "done": "🔧 The work for booking **{ref}** is done. Thank you!",
    "missed": "Booking **{ref}** ({when}) was marked as missed. Ask me if you would like a new time.",
}


def watching(known):
    """True while any booking in `known` can still change."""
    return any(status not in FINAL for status in known.values())


def changes(known):
    """Compare `known` ({reference: last status the customer saw}) with the stored bookings.

    Returns a list of (reference, new status, message for the customer), one per booking whose
    status changed. The caller saves the new statuses, so each change is told once."""
    news = []
    for ref, seen in known.items():
        booking = store.find_booking(ref)
        if booking is None or booking["status"] == seen:
            continue
        when = booking["start"].replace("T", " at ")
        text = MESSAGES.get(booking["status"], "Booking **{ref}** is now " + booking["status"] + ".")
        news.append((ref, booking["status"], text.format(ref=ref, when=when)))
    return news


def note_for_model(news):
    """What the agent reads in front of the customer's next message."""
    return " ".join(f"The workshop changed booking {ref} to {status}; the customer was told in the chat."
                    for ref, status, _ in news)
