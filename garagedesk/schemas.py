"""The arguments of each tool (their JSON Schema is what the model reads), and
the booking record we store. docs/DATA.md explains every field.

The schema is a prompt too: the model fills in an argument from its description (Week 3, Session 1,
section 6; Week 5, Session 1, section 2).
"""
import datetime
import re
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, NaiveDatetime

from garagedesk import cars

SERVICE_DESCRIPTION = "Service id, e.g. oil_change. Call get_service_price without a service to see them all."

# pending: the customer pressed Confirm, the shop has not confirmed yet.
# confirmed: the admin accepted it. done: the job was carried out.
# cancelled: by the customer or the admin; it no longer holds a mechanic or a lift.
# missed: the customer did not come (shop_docs/cancellation.md).
Status = Literal["pending", "confirmed", "done", "cancelled", "missed"]
OPEN_STATUSES = ("pending", "confirmed")  # may still be cancelled; the others are history
Urgency = Literal["routine", "soon", "urgent"]
URGENCY_DESCRIPTION = ("How urgent the customer's problem is: routine (planned maintenance), soon (something is wrong "
                       "but the car drives normally), urgent (a safety problem, e.g. brakes, or the car "
                       "barely drives).")


def phone_key(phone):
    """'+351 912 345 678', '+351-912-345-678' and '+351912345678' are the same phone: digits only,
    with a leading + kept. Used to store a phone and to compare one the customer types with it."""
    phone = (phone or "").strip()
    digits = re.sub(r"\D", "", phone)
    if phone.startswith("00"):
        return "+" + digits[2:]
    if phone.startswith("+"):
        return "+" + digits
    return digits


def same_phone(typed, stored):
    """True if `typed` is the phone in a booking, however either is written. Either one may leave out the
    country code (1 to 3 digits): '913 788 184' finds '+351 913 788 184', and the other way round. At least
    9 digits, so a few digits never match many customers."""
    typed_digits = phone_key(typed).lstrip("+")
    stored_digits = phone_key(stored).lstrip("+")
    if len(typed_digits) < 9 or len(stored_digits) < 9:
        return False
    if abs(len(typed_digits) - len(stored_digits)) > 3:  # more than a country code apart
        return False
    return typed_digits.endswith(stored_digits) or stored_digits.endswith(typed_digits)


def check_phone(phone):
    """Refuses what cannot be a phone number, and returns the rest in the form we store."""
    clean_phone = phone_key(phone)
    right_length = re.fullmatch(r"\+?\d{9,15}", clean_phone)
    strange_character = re.search(r"[^\d\s()+.-]", phone)
    if not right_length or strange_character:
        raise ValueError("a phone number has 9 to 15 digits; ask the customer for it")
    return clean_phone


# Required: the customer needs it, with the reference, to look up or cancel a booking (proposal, plan item 1).
Phone = Annotated[str, AfterValidator(check_phone)]

# A make we know (data/cars.json) and a model, stored in one form: 'vw golf' -> 'Volkswagen Golf'.
Car = Annotated[str, AfterValidator(cars.normalize)]


class WarningLightReading(BaseModel):
    """What Gemini reads from a customer's photo: a warning light on the dashboard, or damage to the car."""
    is_dashboard: bool = Field(description="False if the photo does not show a car's dashboard")
    damage: Literal["none", "minor", "serious"] = Field(
        default="none", description="Damage to a car that the photo shows. serious: it may not be safe to drive, e.g. "
                                    "after a crash, a wheel or a light broken off, smoke, a leak. minor: a scratch or a "
                                    "small dent. none: no damage, or no car")
    light: str | None = Field(default=None, description="The lit warning light in a few words, e.g. 'oil pressure'; "
                                                        "null if no warning light is lit")
    color: Literal["red", "amber", "green", "blue", "other"] | None = None
    service: str | None = Field(default=None, description="The service id that fits, from the list in the "
                                                          "instruction; null if none fits or no light is lit")
    urgency: Urgency | None = Field(default=None, description=URGENCY_DESCRIPTION)


class AdminSummary(BaseModel):
    """What Gemini writes about a new booking, for the admin's card."""
    summary: str = Field(description="One line, at most 20 words, e.g. 'Dacia Sandero, squeaking brakes, soon.'")


class Booking(BaseModel):
    """One visit to the workshop. All visits with the same plate are that car's repair history."""
    reference: str                      # GD-0001, given by the store
    status: Status = "pending"
    created_at: datetime.datetime
    # the customer: only what the shop needs to reach them
    customer_name: str
    phone: Phone                        # stored as phone_key(), e.g. +351912345678
    # the car
    car: str                            # make and model, e.g. "Dacia Sandero"
    plate: str | None = None
    # the job
    problem: str | None = None          # the customer's own words
    urgency: Urgency = "routine"
    service: str                        # service id from data/shop.json
    service_name: str
    price_eur: float                    # the price when booked, so a later price change does not alter it
    start: datetime.datetime
    end: datetime.datetime
    mechanic: str
    lift: str | None = None             # None when the service needs no lift
    # filled in later
    admin_summary: str | None = None    # short summary for the admin page, written by Gemini
    admin_note: str | None = None       # what the mechanic or admin wrote after the visit


class GetServicePrice(BaseModel):
    service: str | None = Field(default=None, description=SERVICE_DESCRIPTION + " Leave empty to list every service.")


class CheckAvailability(BaseModel):
    service: str = Field(description=SERVICE_DESCRIPTION)
    day: datetime.date | None = Field(default=None, description="The day the customer wants, YYYY-MM-DD. "
                                      "Leave empty when they want the soonest time")


class BookSlot(BaseModel):
    service: str = Field(description=SERVICE_DESCRIPTION)
    # NaiveDatetime: no time zone. Every time in the app is the workshop's own (clock.py).
    start: NaiveDatetime = Field(description="Start time, one returned by check_availability, YYYY-MM-DDTHH:MM")
    customer_name: str = Field(description="Customer's name")
    car: Car = Field(description="Make and model, e.g. 'Dacia Sandero'. Both are needed: ask for the model "
                                 "if the customer gives only the make")
    plate: str | None = Field(default=None, description="Number plate, only if the customer gave it")
    # No example number here: when the customer had not given a phone, the model used the example as theirs
    # (eval/conversations.json, missing_phone). It needs a way to say there is none; the check refuses it.
    phone: Phone = Field(description="The phone number exactly as the customer wrote it in this conversation. If they "
                                     "have not written one, pass 'not given': never make one up. Required: with the "
                                     "reference it is how the customer can look up or cancel the booking later")
    problem: str | None = Field(default=None, description="The problem in the customer's own words, short")
    urgency: Urgency = Field(default="routine", description=URGENCY_DESCRIPTION)


OWNER_PHONE_DESCRIPTION = ("The phone number the customer gave when booking, as they type it now. Ask for it: "
                           "without the right phone the booking is not shown or cancelled")


class FindBooking(BaseModel):
    reference: str = Field(description="Booking reference, like GD-0001")
    phone: str = Field(description=OWNER_PHONE_DESCRIPTION)


class CancelBooking(BaseModel):
    reference: str = Field(description="Booking reference, like GD-0001")
    phone: str = Field(description=OWNER_PHONE_DESCRIPTION)


class SearchShopDocs(BaseModel):
    question: str = Field(description="The customer's question in a few words, e.g. 'warranty on parts', "
                                      "'pay with MB WAY', 'cancel booking'")
