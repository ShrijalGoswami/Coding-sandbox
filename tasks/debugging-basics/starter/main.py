"""Print a few sample invoices using the ``pricing`` package.

Run with ``python main.py``. Every scenario is independent: if one of them
raises, the error is printed and the remaining scenarios still run.
"""

from collections.abc import Callable, Sequence
from decimal import Decimal

from pricing import (
    DEFAULT_RULES,
    DiscountRule,
    FixedAmountCoupon,
    LineItem,
    OrderSummary,
    PercentOffOverThreshold,
    calculate_order,
)

WELCOME5 = FixedAmountCoupon(
    code="WELCOME5", amount=Decimal("5.00"), min_subtotal=Decimal("20.00")
)
STAFF15 = PercentOffOverThreshold(
    code="STAFF15", percent=Decimal("15"), min_subtotal=Decimal("0.00")
)

GRINDER = ("GRD-100", "Burr coffee grinder", Decimal("149.00"))
FILTERS = ("FLT-200", "Paper filters (100 pk)", Decimal("4.99"))
MUG = ("MUG-001", "Ceramic mug", Decimal("12.50"))
KETTLE = ("KET-002", "Pour-over kettle", Decimal("25.00"))
BEANS = ("BEA-250", "Single-origin beans 250g", Decimal("16.70"))


def line(product: tuple[str, str, Decimal], quantity: int) -> LineItem:
    sku, name, price = product
    return LineItem(sku=sku, name=name, unit_price=price, quantity=quantity)


SCENARIOS: list[tuple[str, Callable[[], list[LineItem]], Sequence[DiscountRule]]] = [
    ("Order #1001 - large order", lambda: [line(GRINDER, 2)], DEFAULT_RULES),
    ("Order #1002 - small order", lambda: [line(FILTERS, 3)], DEFAULT_RULES),
    (
        "Order #1003 - exactly at the 100.00 bulk threshold",
        lambda: [line(MUG, 4), line(KETTLE, 2)],
        DEFAULT_RULES,
    ),
    (
        "Order #1004 - WELCOME5 coupon (min. spend 20.00)",
        lambda: [line(BEANS, 1), line(MUG, 1)],
        (*DEFAULT_RULES, WELCOME5),
    ),
    ("Order #1005 - staff discount (15% off)", lambda: [line(BEANS, 1)], (STAFF15,)),
    ("Order #1006 - empty cart", lambda: [], DEFAULT_RULES),
]

VALIDATION_CASES: list[tuple[str, Callable[[], LineItem]]] = [
    ("quantity=0", lambda: line(MUG, 0)),
    ("quantity=-2", lambda: line(MUG, -2)),
    ("quantity=1.5", lambda: line(MUG, 1.5)),  # type: ignore[arg-type]
    ("unit_price=12.5 (float)", lambda: LineItem("MUG-001", "Ceramic mug", 12.5, 1)),  # type: ignore[arg-type]
]


def print_invoice(summary: OrderSummary) -> None:
    print(f"  {'SKU':<10}{'Item':<26}{'Qty':>5}{'Unit':>10}{'Amount':>11}")
    for invoice_line in summary.lines:
        print(
            f"  {invoice_line.sku:<10}{invoice_line.name:<26}{invoice_line.quantity:>5}"
            f"{invoice_line.unit_price:>10}{invoice_line.total:>11}"
        )
    print("  " + "-" * 62)
    codes = ", ".join(summary.applied_discounts) or "none"
    discount = f"-{summary.discount}" if summary.discount else str(summary.discount)
    print(f"  {'Subtotal':<51}{summary.subtotal:>11}")
    print(f"  {'Discounts applied: ' + codes:<51}{discount:>11}")
    print(f"  {'Total (' + summary.currency + ')':<51}{summary.total:>11}")


def main() -> int:
    for title, build_items, rules in SCENARIOS:
        print(title)
        try:
            print_invoice(calculate_order(build_items(), rules=rules))
        except Exception as exc:  # keep going so every scenario is shown
            print(f"  ERROR {type(exc).__name__}: {exc}")
        print()

    print("Input validation")
    for label, build_item in VALIDATION_CASES:
        try:
            item = build_item()
        except (TypeError, ValueError) as exc:
            print(f"  {label:<26} rejected  {type(exc).__name__}: {exc}")
        else:
            print(
                f"  {label:<26} accepted  quantity={item.quantity!r}, unit_price={item.unit_price}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
