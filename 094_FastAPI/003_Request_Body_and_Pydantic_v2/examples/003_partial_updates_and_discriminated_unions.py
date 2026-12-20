"""Example 003: Partial updates (PATCH) with exclude_unset and Discriminated Unions.

Demonstrates:
- Distinguishing omitted fields from explicit nulls via model_dump(exclude_unset=True).
- Fast, unambiguous polymorphic payloads with Field(discriminator="method").
- Clean OpenAPI oneOf + discriminator schema generation.
"""

from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

app = FastAPI(title="PATCH Updates & Discriminated Unions Demo")

PROFILES_DB: dict[str, dict[str, str | None]] = {
    "u-1": {
        "display_name": "Sara",
        "bio": "Backend Engineer",
        "website": "https://sara.dev",
    }
}


class ProfilePatch(BaseModel):
    """Partial update payload where omitted fields stay untouched."""

    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=2, max_length=50)
    bio: str | None = Field(default=None, max_length=200)
    website: str | None = Field(default=None, max_length=200)


class CardPayment(BaseModel):
    """Credit/debit card payment branch."""

    model_config = ConfigDict(extra="forbid")

    method: Literal["card"]
    last4: str = Field(pattern=r"^\d{4}$")
    amount_cents: int = Field(gt=0)


class BankPayment(BaseModel):
    """Bank transfer payment branch."""

    model_config = ConfigDict(extra="forbid")

    method: Literal["bank"]
    iban: str = Field(pattern=r"^[A-Z]{2}\d{2}[A-Z0-9]{10,30}$")
    amount_cents: int = Field(gt=0)


PaymentPayload = Annotated[CardPayment | BankPayment, Field(discriminator="method")]


@app.patch("/profiles/{profile_id}")
def patch_profile(profile_id: str, patch: ProfilePatch) -> dict[str, object]:
    """Update only fields explicitly provided in the JSON request body."""
    if profile_id not in PROFILES_DB:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Profile not found")

    updates = patch.model_dump(exclude_unset=True)
    PROFILES_DB[profile_id].update(updates)
    return {
        "updated_fields": sorted(updates.keys()),
        "profile": PROFILES_DB[profile_id],
    }


@app.post("/payments", status_code=status.HTTP_202_ACCEPTED)
def submit_payment(payment: PaymentPayload) -> dict[str, object]:
    """Dispatch polymorphic payment payloads using a Literal discriminator tag."""
    if isinstance(payment, CardPayment):
        return {
            "status": "queued",
            "channel": "card_gateway",
            "reference": f"card-****{payment.last4}",
            "amount_cents": payment.amount_cents,
        }
    return {
        "status": "queued",
        "channel": "sepa_gateway",
        "reference": f"iban-{payment.iban[:6]}***",
        "amount_cents": payment.amount_cents,
    }


def run_self_tests() -> None:
    """Verify PATCH exclude_unset semantics and discriminated union routing."""
    from fastapi.testclient import TestClient

    client = TestClient(app)

    # Clear website explicitly with null while leaving display_name untouched
    patch_resp = client.patch(
        "/profiles/u-1",
        json={"bio": "Staff Systems Architect", "website": None},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json() == {
        "updated_fields": ["bio", "website"],
        "profile": {
            "display_name": "Sara",
            "bio": "Staff Systems Architect",
            "website": None,
        },
    }
    print("PATCH /profiles/u-1 ->", patch_resp.status_code, patch_resp.json())

    card_resp = client.post(
        "/payments",
        json={"method": "card", "last4": "4242", "amount_cents": 2500},
    )
    assert card_resp.status_code == 202
    assert card_resp.json()["channel"] == "card_gateway"
    print("POST /payments (card) ->", card_resp.status_code, card_resp.json())

    bank_resp = client.post(
        "/payments",
        json={"method": "bank", "iban": "DE89370400440532013000", "amount_cents": 9900},
    )
    assert bank_resp.status_code == 202
    assert bank_resp.json()["channel"] == "sepa_gateway"
    print("POST /payments (bank) ->", bank_resp.status_code, bank_resp.json())

    unknown_resp = client.post(
        "/payments",
        json={"method": "crypto", "amount_cents": 1000},
    )
    assert unknown_resp.status_code == 422
    assert unknown_resp.json()["detail"][0]["type"] == "union_tag_invalid"
    print("POST /payments (invalid tag) ->", unknown_resp.status_code, "union_tag_invalid")

    print("All Chapter 003 Example 003 checks passed.")


if __name__ == "__main__":
    run_self_tests()
