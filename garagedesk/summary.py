"""One line about a new booking for the admin's card, written by Gemini (proposal, plan item 6).

Gemini gets only what the line needs: the car, the service, the problem and the urgency. The customer's
name, phone and plate are not sent. The summary is a convenience: if the call fails, the booking stays
as it is, without a summary, and the admin still sees the customer's own words.
"""
from garagedesk import llm, prompts, store
from garagedesk.logs import fields, log
from garagedesk.schemas import AdminSummary

MAX_LENGTH = 200  # characters that fit on the admin's card


def write(booking):
    """The summary as text, or None if Gemini could not write a usable one. Never raises."""
    booking_text = (f"Car: {booking['car']}\nService: {booking['service_name']}\nUrgency: {booking['urgency']}\n"
                    f"<problem>{booking['problem'] or 'not described'}</problem>")
    try:
        instruction = prompts.summary_instruction(store.load_shop())
        interaction = llm.write_json(booking_text, instruction, AdminSummary.model_json_schema())
        if interaction.status != "completed":
            raise ValueError(f"status {interaction.status}")
        summary_line = AdminSummary.model_validate_json(interaction.output_text).summary.strip()
        if not summary_line or len(summary_line) > MAX_LENGTH:
            raise ValueError(f"summary has {len(summary_line)} characters")
        return summary_line
    except Exception as error:  # the API, or a reply that does not fit the schema
        log.warning("no admin summary %s", fields(reference=booking["reference"], error=type(error).__name__))
        return None
