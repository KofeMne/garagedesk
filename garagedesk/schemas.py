"""The arguments of each tool. Their JSON Schema is what the model reads."""
import datetime

from pydantic import BaseModel, Field

SERVICE = "Service id, e.g. oil_change. Call get_service_price without a service to see them all."


class GetServicePrice(BaseModel):
    service: str | None = Field(default=None, description=SERVICE + " Leave empty to list every service.")


class CheckAvailability(BaseModel):
    service: str = Field(description=SERVICE)
    day: datetime.date = Field(description="The day the customer wants, YYYY-MM-DD")


class BookSlot(BaseModel):
    service: str = Field(description=SERVICE)
    start: datetime.datetime = Field(description="Start time, one returned by check_availability, YYYY-MM-DDTHH:MM")
    customer_name: str = Field(description="Customer's name")
    car: str = Field(description="Make, model and plate if given, e.g. 'Renault Clio 12-AB-34'")


class FindBooking(BaseModel):
    reference: str = Field(description="Booking reference, like GD-0001")


class CancelBooking(BaseModel):
    reference: str = Field(description="Booking reference, like GD-0001")
