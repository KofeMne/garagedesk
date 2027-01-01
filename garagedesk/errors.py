"""What the customer reads when a call to Gemini fails, instead of the raw exception.

The course handbook (ch. 2; the labs show it in Week 3, Session 1, section 1): 429 means too many
requests, wait; 5xx means the service has a problem, try again later; 404 means the conversation it was chained on is gone, start a new one.
Retrying a 5xx is llm.py's job; this file only decides what the chat says when it still fails.
"""
from garagedesk.logs import fields, log

BUSY = "I'm getting too many requests right now. Please wait a minute and send your message again."
DOWN = "The AI service is having trouble right now. Please try again in a moment."
LOST = ("I lost the thread of our conversation, so I have started a new one. "
        "Please tell me again what you need.")
BROKEN = "The assistant is not available right now. Please call the workshop, or try again later."
UNKNOWN = "Sorry, something went wrong on my side. Please send your message again."


def status_code(error):
    """The HTTP status of a Gemini error, or None for anything else (a network error, a bug).

    The Interactions API has a class of its own for each error, and they share no public base class with
    the rest of the SDK, so we read `status_code` instead of checking the class (handbook, ch. 2)."""
    return getattr(error, "status_code", None)


def user_message(error):
    """Returns (text for the customer, whether the chat must start a new conversation).

    Logs the error with its type and status only: never the customer's message."""
    code = status_code(error)
    log.error("api call failed %s", fields(error=type(error).__name__, status=code))
    if code == 429:
        return BUSY, False
    if code == 404:
        return LOST, True
    if code is not None and code >= 500:
        return DOWN, False
    if code is not None:  # 400, 401, 403: a wrong key or request, the customer cannot fix it
        return BROKEN, False
    return UNKNOWN, False
