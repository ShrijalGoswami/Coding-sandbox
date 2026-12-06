"""Evaluator-only tests for the debugging-basics task. Never shipped to candidates."""

from decimal import Decimal

import pytest

from pricing import (
    DEFAULT_CURRENCY,
    DEFAULT_RULES,
    FixedAmountCoupon,
    LineItem,
    PercentOffOverThreshold,
    apply_discounts,
    calculate_order,
    line_total,
    to_money,
)

WELCOME5 = FixedAmountCoupon(
    code="WELCOME5", amount=Decimal("5.00"), min_subtotal=Decimal("20.00")
)
STAFF15 = PercentOffOverThreshold(
    code="STAFF15", percent=Decimal("15"), min_subtotal=Decimal("0.00")
)


def item(
    price: str, quantity: int = 1, sku: str = "SKU-1", currency: str = "USD"
) -> LineItem:
    return LineItem(
        sku=sku,
        name=f"Product {sku}",
        unit_price=Decimal(price),
        quantity=quantity,
        currency=currency,
    )


# --- Empty order -----------------------------------------------------------


def test_hidden_empty_order_is_a_zero_invoice_in_default_currency() -> None:
    summary = calculate_order([], rules=[*DEFAULT_RULES, WELCOME5])

    assert summary.lines == []
    assert summary.subtotal == summary.discount == summary.total == Decimal("0.00")
    assert summary.applied_discounts == [], "no rule can apply to an empty order"
    assert summary.currency == DEFAULT_CURRENCY


# --- Quantity zero / negative and invalid input types -----------------------


@pytest.mark.parametrize("quantity", [0, -1, -25])
def test_hidden_non_positive_quantity_raises_value_error(quantity: int) -> None:
    with pytest.raises(ValueError):
        item("10.00", quantity)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"quantity": 1.5},
        {"quantity": 2.0},
        {"quantity": "3"},
        {"quantity": True},
        {"quantity": None},
        {"unit_price": 12.5},
        {"unit_price": None},
    ],
    ids=[
        "qty-float",
        "qty-whole-float",
        "qty-str",
        "qty-bool",
        "qty-none",
        "price-float",
        "price-none",
    ],
)
def test_hidden_invalid_input_types_raise_type_error(kwargs: dict[str, object]) -> None:
    fields: dict[str, object] = {
        "sku": "MUG-001",
        "name": "Ceramic mug",
        "unit_price": Decimal("12.50"),
        "quantity": 1,
    }
    fields.update(kwargs)
    with pytest.raises(TypeError):
        LineItem(**fields)  # type: ignore[arg-type]


# --- Discount boundary -----------------------------------------------------


@pytest.mark.parametrize(
    ("price", "expected_discount", "expected_total"),
    [
        ("99.99", "0.00", "99.99"),
        ("100.00", "10.00", "90.00"),
        ("100.10", "10.01", "90.09"),
    ],
)
def test_hidden_bulk_discount_threshold_is_inclusive(
    price: str, expected_discount: str, expected_total: str
) -> None:
    summary = calculate_order([item(price)])

    assert summary.discount == Decimal(expected_discount)
    assert summary.total == Decimal(expected_total)


def test_hidden_custom_threshold_rule_is_inclusive() -> None:
    spring = PercentOffOverThreshold(
        code="SPRING5", percent=Decimal("5"), min_subtotal=Decimal("50.00")
    )

    summary = calculate_order([item("12.50", 4)], rules=[spring])  # exactly 50.00

    assert summary.discount == Decimal("2.50")
    assert summary.total == Decimal("47.50")


# --- Decimal rounding -------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2.505", "2.51"),
        ("1.005", "1.01"),
        ("0.125", "0.13"),
        ("2.675", "2.68"),
        ("19.994", "19.99"),
        ("5", "5.00"),
    ],
)
def test_hidden_to_money_rounds_half_up_to_exactly_two_places(
    raw: str, expected: str
) -> None:
    result = to_money(Decimal(raw))

    assert result == Decimal(expected)
    assert str(result) == expected


def test_hidden_line_and_discount_amounts_round_half_up() -> None:
    assert line_total(item("0.125", 5)) == Decimal("0.63")  # 0.625
    assert str(line_total(item("3.00", 3))) == "9.00"

    summary = calculate_order([item("16.70")], rules=[STAFF15])  # 15% of 16.70 = 2.505

    assert summary.discount == Decimal("2.51")
    assert summary.total == Decimal("14.19")
    assert str(summary.subtotal) == "16.70"


# --- Multiple line items ----------------------------------------------------


def test_hidden_multiple_line_items_with_stacked_discounts() -> None:
    items = [
        item("12.50", 4, "MUG"),
        item("25.00", 2, "KET"),
        item("4.99", 3, "FLT"),
        item("16.70", 1, "BEA"),
    ]

    summary = calculate_order(items, rules=[*DEFAULT_RULES, WELCOME5])

    assert [line.sku for line in summary.lines] == ["MUG", "KET", "FLT", "BEA"]
    assert [line.total for line in summary.lines] == [
        Decimal("50.00"),
        Decimal("50.00"),
        Decimal("14.97"),
        Decimal("16.70"),
    ]
    assert summary.subtotal == Decimal("131.67")
    assert summary.discount == Decimal("18.17")  # 13.17 (10%, half-up) + 5.00
    assert summary.total == Decimal("113.50")


def test_hidden_mixed_currencies_are_rejected() -> None:
    with pytest.raises(ValueError):
        calculate_order(
            [item("10.00", sku="A"), item("10.00", sku="B", currency="EUR")]
        )


# --- State leaking between calls --------------------------------------------


def test_hidden_discount_codes_do_not_leak_between_orders() -> None:
    large = calculate_order([item("150.00")])
    small = calculate_order([item("10.00")])

    assert large.applied_discounts == ["BULK10"]
    assert small.applied_discounts == []

    _, first = apply_discounts(Decimal("200.00"), DEFAULT_RULES)
    _, second = apply_discounts(Decimal("200.00"), DEFAULT_RULES)
    assert first == ["BULK10"]
    assert second == ["BULK10"]
    assert first is not second
