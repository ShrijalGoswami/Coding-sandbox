"""Public tests for the ``pricing`` package.

They cover the main documented behaviour but are not a complete
specification: the docstrings in ``pricing/`` are the source of truth.
"""

from decimal import Decimal

import pytest

from pricing import FixedAmountCoupon, LineItem, calculate_order, line_total

WELCOME5 = FixedAmountCoupon(
    code="WELCOME5", amount=Decimal("5.00"), min_subtotal=Decimal("20.00")
)


def make_item(price: str = "10.00", quantity: int = 1, sku: str = "SKU-1") -> LineItem:
    return LineItem(
        sku=sku, name=f"Product {sku}", unit_price=Decimal(price), quantity=quantity
    )


def test_line_total_is_unit_price_times_quantity() -> None:
    assert line_total(make_item("19.99", 3)) == Decimal("59.97")


def test_subtotal_is_the_sum_of_all_line_totals() -> None:
    summary = calculate_order(
        [make_item("19.99", 3, "A"), make_item("5.00", 2, "B")], rules=[]
    )

    assert [line.total for line in summary.lines] == [
        Decimal("59.97"),
        Decimal("10.00"),
    ]
    assert summary.subtotal == Decimal("69.97")
    assert summary.total == Decimal("69.97")


def test_no_bulk_discount_below_the_threshold() -> None:
    summary = calculate_order([make_item("99.99")])

    assert summary.discount == Decimal("0.00")
    assert summary.total == Decimal("99.99")


def test_bulk_discount_applies_at_exactly_the_threshold() -> None:
    summary = calculate_order([make_item("25.00", 4)])  # subtotal 100.00

    assert summary.discount == Decimal("10.00"), (
        "BULK10 gives 10% off orders of 100.00 or more"
    )
    assert summary.total == Decimal("90.00")


def test_bulk_discount_applies_above_the_threshold() -> None:
    summary = calculate_order([make_item("50.00", 4)])  # subtotal 200.00

    assert summary.discount == Decimal("20.00")
    assert summary.total == Decimal("180.00")


def test_coupon_requires_its_minimum_spend() -> None:
    below_minimum = calculate_order([make_item("19.99")], rules=[WELCOME5])
    at_minimum = calculate_order([make_item("20.00")], rules=[WELCOME5])

    assert below_minimum.discount == Decimal("0.00")
    assert at_minimum.discount == Decimal("5.00")
    assert at_minimum.total == Decimal("15.00")


def test_discount_never_makes_the_total_negative() -> None:
    big_coupon = FixedAmountCoupon(code="SORRY50", amount=Decimal("50.00"))

    summary = calculate_order([make_item("4.99")], rules=[big_coupon])

    assert summary.discount == Decimal("4.99")
    assert summary.total == Decimal("0.00")


def test_empty_order_produces_a_zero_invoice() -> None:
    summary = calculate_order([])

    assert summary.lines == []
    assert summary.subtotal == Decimal("0.00")
    assert summary.discount == Decimal("0.00")
    assert summary.total == Decimal("0.00")


def test_zero_quantity_is_rejected() -> None:
    # A line with quantity 0 is not a valid order line (see LineItem docstring).
    with pytest.raises(ValueError):
        make_item(quantity=0)


def test_negative_unit_price_is_rejected() -> None:
    with pytest.raises(ValueError):
        make_item(price="-1.00")


def test_calculate_order_does_not_modify_its_input() -> None:
    items = [make_item("12.50", 4, "A"), make_item("60.00", 1, "B")]
    snapshot = list(items)

    calculate_order(items)

    assert items == snapshot
