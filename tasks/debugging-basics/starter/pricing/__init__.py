"""Order pricing: line items, discount rules and invoice totals.

Typical use::

    from decimal import Decimal
    from pricing import LineItem, calculate_order

    summary = calculate_order([LineItem("MUG-001", "Ceramic mug", Decimal("12.50"), 2)])
    print(summary.total)  # 25.00
"""

from pricing.calculator import (
    InvoiceLine,
    OrderSummary,
    apply_discounts,
    calculate_order,
    line_total,
)
from pricing.discounts import (
    DEFAULT_RULES,
    DiscountRule,
    FixedAmountCoupon,
    PercentOffOverThreshold,
)
from pricing.models import DEFAULT_CURRENCY, LineItem
from pricing.money import to_money

__all__ = [
    "DEFAULT_CURRENCY",
    "DEFAULT_RULES",
    "DiscountRule",
    "FixedAmountCoupon",
    "InvoiceLine",
    "LineItem",
    "OrderSummary",
    "PercentOffOverThreshold",
    "apply_discounts",
    "calculate_order",
    "line_total",
    "to_money",
]
