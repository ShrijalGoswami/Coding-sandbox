"""Invoice calculation: turns line items and discount rules into totals."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal

from pricing.discounts import DEFAULT_RULES, DiscountRule
from pricing.models import DEFAULT_CURRENCY, LineItem
from pricing.money import ZERO, to_money


@dataclass(frozen=True)
class InvoiceLine:
    """A priced line on the invoice."""

    sku: str
    name: str
    quantity: int
    unit_price: Decimal
    total: Decimal


@dataclass(frozen=True)
class OrderSummary:
    """Result of :func:`calculate_order`. All amounts are in cents."""

    lines: list[InvoiceLine]
    subtotal: Decimal
    discount: Decimal
    total: Decimal
    applied_discounts: list[str]
    currency: str


def line_total(item: LineItem) -> Decimal:
    """Return ``unit_price * quantity`` for ``item``, rounded to cents."""
    return to_money(item.unit_price * item.quantity)


def apply_discounts(
    subtotal: Decimal,
    rules: Iterable[DiscountRule],
    applied: list[str] | None = None,
) -> tuple[Decimal, list[str]]:
    """Evaluate ``rules`` against ``subtotal``.

    Args:
        subtotal: The pre-discount order subtotal.
        rules: Discount rules to evaluate, in order.
        applied: Optional list to append the codes of matching rules to, for
            callers that collect codes across several calls.

    Returns:
        ``(discount, codes)``: the summed discount, capped at ``subtotal``, and
        the codes of the rules that granted a non-zero discount, in rule order.
    """
    if applied is None:
        applied = []
    discount = ZERO
    for rule in rules:
        amount = rule.amount_for(subtotal)
        if amount > 0:
            discount += amount
            applied.append(rule.code)
    return min(discount, subtotal), applied


def calculate_order(
    items: Sequence[LineItem],
    rules: Sequence[DiscountRule] = DEFAULT_RULES,
) -> OrderSummary:
    """Price an order.

    * Each line total is ``unit_price * quantity`` rounded to cents.
    * The subtotal is the sum of the line totals.
    * Discount rules are evaluated against the subtotal (see ``discounts.py``);
      ``total = subtotal - discount`` and is never negative.
    * An empty order is valid: it produces a summary with no lines, all
      amounts ``0.00`` and the default currency.
    * Every line must use the same currency, otherwise ``ValueError``.

    ``items`` is never modified.
    """
    currency = items[0].currency if items else DEFAULT_CURRENCY
    if any(item.currency != currency for item in items):
        raise ValueError("all line items in an order must use the same currency")

    lines = [
        InvoiceLine(
            sku=item.sku,
            name=item.name,
            quantity=item.quantity,
            unit_price=item.unit_price,
            total=line_total(item),
        )
        for item in items
    ]
    subtotal = to_money(sum((line.total for line in lines), ZERO))
    discount, applied = apply_discounts(subtotal, rules)
    return OrderSummary(
        lines=lines,
        subtotal=subtotal,
        discount=discount,
        total=to_money(subtotal - discount),
        applied_discounts=applied,
        currency=currency,
    )
