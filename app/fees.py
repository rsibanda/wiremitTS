"""Fee calculation for Wiremit transfers.

Rule: the fee is 3% of the amount, with a minimum fee of USD 2.00.

Fixes to the original function:
  1. The rate was 0.3 (30%), it must be 0.03 (3%).
  2. `fee == 2` compared instead of assigning, so the minimum was never applied.
  3. round(fee) rounded to whole dollars; money must keep 2 decimal places (cents).
  4. It used floats, which cannot represent most cents exactly
     (e.g. 66.67 * 0.03 = 2.0001000000000002). We use Decimal instead and
     round half-up, the way people expect money to round.
"""

from decimal import ROUND_HALF_UP, Decimal

FEE_RATE = Decimal("0.03")
MINIMUM_FEE = Decimal("2.00")
CENT = Decimal("0.01")


def calculate_fee(amount: Decimal) -> Decimal:
    """Return the fee for a transfer amount, rounded to cents."""
    amount = Decimal(str(amount))  # str() avoids float artefacts if a float is passed
    if amount < 0:
        raise ValueError("amount cannot be negative")
    fee = (amount * FEE_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    return max(fee, MINIMUM_FEE)


def calculate_total(amount: Decimal) -> Decimal:
    """Return what the customer pays: the amount plus the fee."""
    amount = Decimal(str(amount))
    return (amount + calculate_fee(amount)).quantize(CENT)
