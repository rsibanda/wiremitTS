"""Request validation and response formatting."""

from decimal import Decimal, InvalidOperation

from pydantic import BaseModel, ConfigDict, Field, field_validator

MIN_AMOUNT = Decimal("10.00")
MAX_AMOUNT = Decimal("1000.00")
STATUSES = ("PENDING", "PAID", "FAILED", "CANCELLED")


class TransferCreate(BaseModel):
    """Body of POST /transfers."""

    # Unknown fields are rejected so typos like "ammount" don't pass silently.
    model_config = ConfigDict(extra="forbid")

    # strict=True: the id must be a JSON integer, not "1" or true.
    customerId: int = Field(strict=True, gt=0)
    recipientId: int = Field(strict=True, gt=0)
    amount: Decimal

    @field_validator("amount", mode="before")
    @classmethod
    def amount_must_be_number_or_numeric_string(cls, value):
        if isinstance(value, bool) or not isinstance(value, (int, float, str)):
            raise ValueError("must be a number, for example 100.00")
        try:
            # str() keeps 66.67 as 66.67 instead of 66.670000000000001705...
            return Decimal(str(value))
        except InvalidOperation:
            raise ValueError("must be a number, for example 100.00") from None

    @field_validator("amount")
    @classmethod
    def amount_must_be_in_range_with_cents(cls, value: Decimal) -> Decimal:
        if not value.is_finite():
            raise ValueError("must be a number, for example 100.00")
        if value.as_tuple().exponent < -2:
            raise ValueError("must have at most 2 decimal places (cents)")
        if not (MIN_AMOUNT <= value <= MAX_AMOUNT):
            raise ValueError("must be between 10.00 and 1000.00 USD")
        return value


def money(value: Decimal) -> str:
    """Money goes out as a string with 2 decimals, e.g. "103.00", so clients
    never parse it into a float and lose cents."""
    return f"{value:.2f}"


def transfer_to_json(row: dict) -> dict:
    """Turn a transfers table row into the API's camelCase JSON shape."""
    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "recipientId": row["recipient_id"],
        "amount": money(row["amount"]),
        "fee": money(row["fee"]),
        "total": money(row["total"]),
        "currency": "USD",
        "status": row["status"],
        "createdAt": row["created_at"].isoformat(),
        "updatedAt": row["updated_at"].isoformat(),
    }
