"""Example 002: Custom field/model validators, computed fields, and aliases.

Demonstrates:
- Field-level normalization & validation using @field_validator.
- Cross-field invariant enforcement using @model_validator(mode="after").
- Derived response attributes using @computed_field.
- CamelCase JSON aliases with populate_by_name=True.
"""

from datetime import date

from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator, model_validator

app = FastAPI(title="Pydantic v2 Validators & Computed Fields Demo")


class BookingRequest(BaseModel):
    """Hotel booking contract enforcing date ordering and promo normalization."""

    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    guest_name: str = Field(alias="guestName", min_length=2, max_length=80)
    check_in: date = Field(alias="checkIn")
    check_out: date = Field(alias="checkOut")
    nightly_rate: float = Field(alias="nightlyRate", gt=0)
    promo_code: str | None = Field(default=None, alias="promoCode")

    @field_validator("promo_code")
    @classmethod
    def normalize_promo_code(cls, value: str | None) -> str | None:
        """Uppercase and validate optional promotional codes."""
        if value is None:
            return None
        cleaned = value.strip().upper()
        if not cleaned.isalnum() or len(cleaned) < 4:
            raise ValueError("promoCode must be alphanumeric and at least 4 characters")
        return cleaned

    @model_validator(mode="after")
    def validate_stay_window(self) -> "BookingRequest":
        """Ensure check-out is strictly after check-in and stay does not exceed 30 nights."""
        nights = (self.check_out - self.check_in).days
        if nights <= 0:
            raise ValueError("checkOut must be strictly after checkIn")
        if nights > 30:
            raise ValueError("Bookings cannot exceed 30 nights")
        return self


class BookingSummary(BaseModel):
    """Response model leveraging @computed_field for derived totals."""

    guest_name: str
    nights: int
    nightly_rate: float
    discount_percent: float = 0.0

    @computed_field
    @property
    def total_price(self) -> float:
        """Automatically serialized into JSON output as total_price."""
        gross = self.nights * self.nightly_rate
        return round(gross * (1.0 - self.discount_percent / 100.0), 2)


@app.post("/bookings", response_model=BookingSummary)
def create_booking(booking: BookingRequest) -> BookingSummary:
    """Validate booking dates and return a computed price summary."""
    nights = (booking.check_out - booking.check_in).days
    discount = 15.0 if booking.promo_code == "SAVE15" else 0.0
    return BookingSummary(
        guest_name=booking.guest_name,
        nights=nights,
        nightly_rate=booking.nightly_rate,
        discount_percent=discount,
    )


def run_self_tests() -> None:
    """Verify aliases, field_validator normalization, model_validator errors, and computed_field."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    valid_resp = client.post(
        "/bookings",
        json={
            "guestName": "Grace Hopper",
            "checkIn": "2026-07-01",
            "checkOut": "2026-07-05",
            "nightlyRate": 200.0,
            "promoCode": "  save15 ",
        },
    )
    assert valid_resp.status_code == 200
    assert valid_resp.json() == {
        "guest_name": "Grace Hopper",
        "nights": 4,
        "nightly_rate": 200.0,
        "discount_percent": 15.0,
        "total_price": 680.0,
    }
    print("POST /bookings (valid + promo) ->", valid_resp.status_code, valid_resp.json())

    bad_dates_resp = client.post(
        "/bookings",
        json={
            "guestName": "Alan Turing",
            "checkIn": "2026-07-10",
            "checkOut": "2026-07-08",
            "nightlyRate": 150.0,
        },
    )
    assert bad_dates_resp.status_code == 422
    assert "checkOut must be strictly after checkIn" in bad_dates_resp.text
    print("POST /bookings (invalid dates) ->", bad_dates_resp.status_code, "date invariant caught")

    bad_promo_resp = client.post(
        "/bookings",
        json={
            "guestName": "Alan Turing",
            "checkIn": "2026-07-10",
            "checkOut": "2026-07-12",
            "nightlyRate": 150.0,
            "promoCode": "!!",
        },
    )
    assert bad_promo_resp.status_code == 422
    print("POST /bookings (invalid promo) ->", bad_promo_resp.status_code, "promo validator caught")

    print("All Chapter 003 Example 002 checks passed.")


if __name__ == "__main__":
    run_self_tests()
