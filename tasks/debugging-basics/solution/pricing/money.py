"""Money helpers shared by the pricing package.

Every monetary amount handled by this package is a :class:`~decimal.Decimal`
holding exactly two decimal places (whole cents). Finance uses commercial
rounding: an exact half cent is always rounded *up*, never to the nearest
even cent.
"""

from decimal import ROUND_HALF_UP, Decimal

#: The smallest unit of currency we bill in.
CENT = Decimal("0.01")
#: Zero, already expressed in cents.
ZERO = Decimal("0.00")


def to_money(value: Decimal | int | str) -> Decimal:
    """Round ``value`` to whole cents.

    Half cents are rounded up (``Decimal("2.505")`` -> ``Decimal("2.51")``) and
    the result always carries exactly two decimal places
    (``to_money(5)`` -> ``Decimal("5.00")``).

    Args:
        value: An exact amount. ``float`` is never used for money in this
            package because binary floats cannot represent most cents exactly.

    Returns:
        The amount as a ``Decimal`` quantized to cents.
    """
    return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)
