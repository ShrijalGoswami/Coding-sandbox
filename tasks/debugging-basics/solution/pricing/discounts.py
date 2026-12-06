"""Discount rules.

A rule looks at an order subtotal and returns how much to take off it. Rules
are evaluated independently against the *pre-discount* subtotal; the
calculator adds the results up and caps the sum so a total never goes below
zero.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from pricing.money import ZERO, to_money


class DiscountRule(Protocol):
    """Anything with a ``code`` and an ``amount_for(subtotal)`` method."""

    code: str

    def amount_for(self, subtotal: Decimal) -> Decimal:
        """Return the discount (in cents, >= 0) this rule grants for ``subtotal``."""
        ...


@dataclass(frozen=True)
class PercentOffOverThreshold:
    """Take ``percent`` % off the whole order once it reaches ``min_subtotal``.

    The threshold is inclusive: with ``min_subtotal=Decimal("100.00")`` an
    order of exactly 100.00 qualifies. The discount is rounded to cents.
    """

    code: str
    percent: Decimal
    min_subtotal: Decimal

    def amount_for(self, subtotal: Decimal) -> Decimal:
        if subtotal >= self.min_subtotal:
            return to_money(subtotal * self.percent / 100)
        return ZERO


@dataclass(frozen=True)
class FixedAmountCoupon:
    """Take a flat ``amount`` off orders of at least ``min_subtotal``.

    The discount never exceeds the subtotal itself.
    """

    code: str
    amount: Decimal
    min_subtotal: Decimal = ZERO

    def amount_for(self, subtotal: Decimal) -> Decimal:
        if subtotal >= self.min_subtotal:
            return min(to_money(self.amount), subtotal)
        return ZERO


#: Rules applied to every order unless the caller passes its own list.
#: BULK10: 10% off orders of 100.00 or more.
DEFAULT_RULES: tuple[DiscountRule, ...] = (
    PercentOffOverThreshold(
        code="BULK10", percent=Decimal("10"), min_subtotal=Decimal("100.00")
    ),
)
