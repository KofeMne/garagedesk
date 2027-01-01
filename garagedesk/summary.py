"""One line about a new booking for the admin's card, written by Gemini (proposal, plan item 6).

Gemini gets only what the line needs: the car, the service, the problem and the urgency. The customer's
name, phone and plate are not sent. The summary is a convenience: if the call fails, the booking stays
as it is, without a summary, and the admin still sees the customer's own words.
"""
from garagedesk import llm, prompts, store
from garagedesk.logs import fields, log
from garagedesk.schemas import AdminSummary


def write(booking):
    """The summary as text, or None if Gemini could not write a usable one. Never raises."""
    text = (f"Car: {booking['car']}\nService: {booking['service_name']}\nUrgency: {booking['urgency']}\n"
            f"<problem>{booking['problem'] or 'not described'}</problem>")
    try:
        reply = llm.write_json(text, prompts.summary_instruction(store.load_shop()), AdminSummary.model_json_schema())
        if reply.status != "completed":
            raise ValueError(f"status {reply.status}")
        return AdminSummary.model_validate_json(reply.output_text).summary.strip()
    except Exception as error:  # the API, or a reply that does not fit the schema
        log.warning("no admin summary %s", fields(reference=booking["reference"], error=type(error).__name__))
        return None
