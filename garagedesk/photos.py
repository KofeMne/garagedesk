"""A customer's photo (a warning light, or damage to the car): read it once, check the reading,
and turn it into a note for the agent.

The agent never gets the image itself. An image in the conversation is counted
again on every later message (about 1,000 tokens each time), while the checked
reading is one short line (handbook, Chapter 4).
"""
import base64

from pydantic import ValidationError

from garagedesk import llm, prompts, store
from garagedesk.schemas import WarningLightReading

# The file types we accept, by extension, and how the API names them.
MIME_TYPES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}
QUESTION = ("Which warning light is lit on this dashboard, which service fits, and how urgent is it? "
            "If it is no dashboard: does the photo show damage to a car?")


def mime_type(filename):
    """The image's mime type, or None if we do not accept this kind of file."""
    return MIME_TYPES.get(filename.rsplit(".", 1)[-1].lower()) if "." in filename else None


def read_warning_light(data, mime):
    """Ask Gemini what the photo shows. Returns a checked WarningLightReading, or raises ValueError."""
    if mime not in MIME_TYPES.values():
        raise ValueError("Only PNG, JPG and WEBP photos can be read.")
    shop = store.load_shop()
    reply = llm.read_image(base64.b64encode(data).decode("ascii"), mime, prompts.photo_instruction(shop),
                           QUESTION, WarningLightReading.model_json_schema())
    if reply.status != "completed" or not reply.output_text:
        raise ValueError("The photo could not be read.")
    try:
        reading = WarningLightReading.model_validate_json(reply.output_text)
    except ValidationError as error:
        raise ValueError("The photo's reading did not have the expected form.") from error
    return check(reading, shop)


def check(reading, shop):
    """Our rules on the reading: only a service that exists, and only the damage if the photo is no dashboard."""
    if not reading.is_dashboard:
        return WarningLightReading(is_dashboard=False, damage=reading.damage)
    if reading.service not in {s["id"] for s in shop["services"]}:
        reading = reading.model_copy(update={"service": None})
    return reading


def note(reading):
    """The line the agent reads in front of the customer's message."""
    if not reading.is_dashboard:
        if reading.damage == "serious":
            return "The customer sent a photo of a car with serious damage. It is not safe to drive."
        if reading.damage == "minor":
            return ("The customer sent a photo of a car with a scratch or a small dent. "
                    "None of our services repairs that.")
        return ("The customer sent a photo, but it does not show a car's dashboard or any damage to a car. "
                "Ask what is wrong with the car.")
    if not reading.light:
        return "The customer sent a photo of their dashboard. No warning light is lit on it."
    text = f"The customer sent a photo of their dashboard: the {reading.color or ''} '{reading.light}' light is lit"
    if reading.urgency:
        text += f", urgency {reading.urgency}"
    if reading.service:
        return text + f". The service that fits is {reading.service}."
    return text + ". None of our services clearly fits: suggest diagnostics or a phone call."
