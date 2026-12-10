from decimal import Decimal

import pytest

from app.fees import calculate_fee, calculate_total


@pytest.mark.parametrize(
    "amount, expected_fee",
    [
        # The cases from the brief
        ("10.00", "2.00"),
        ("50.00", "2.00"),
        ("66.67", "2.00"),
        ("100.00", "3.00"),
        ("1000.00", "30.00"),
        # Extra edge cases
        ("66.66", "2.00"),    # 1.9998 -> below minimum
        ("66.68", "2.00"),    # 2.0004 -> rounds to 2.00
        ("66.84", "2.01"),    # 2.0052 -> first amount above the minimum fee
        ("75.00", "2.25"),
        ("123.45", "3.70"),   # 3.7035 -> 3.70
        ("150.50", "4.52"),   # 4.515  -> half rounds up to 4.52
    ],
)
def test_calculate_fee(amount, expected_fee):
    assert calculate_fee(Decimal(amount)) == Decimal(expected_fee)


def test_fee_always_has_two_decimal_places():
    assert str(calculate_fee(Decimal("100"))) == "3.00"
    assert str(calculate_fee(Decimal("10"))) == "2.00"


def test_float_input_is_handled_without_float_errors():
    assert calculate_fee(66.67) == Decimal("2.00")
    assert calculate_fee(100) == Decimal("3.00")


def test_negative_amount_is_rejected():
    with pytest.raises(ValueError):
        calculate_fee(Decimal("-1"))


@pytest.mark.parametrize(
    "amount, expected_total",
    [("10.00", "12.00"), ("100.00", "103.00"), ("1000.00", "1030.00"), ("66.67", "68.67")],
)
def test_calculate_total(amount, expected_total):
    assert calculate_total(Decimal(amount)) == Decimal(expected_total)
