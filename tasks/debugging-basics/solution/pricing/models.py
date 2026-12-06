"""Domain objects for order pricing."""

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

#: Currency used when an order has no lines to take it from.
DEFAULT_CURRENCY = "USD"


@dataclass(frozen=True)
class LineItem:
    """One product line on an order.

    Attributes:
        sku: Stock-keeping unit, e.g. ``"MUG-001"``. Must not be blank.
        name: Product name printed on the invoice.
        unit_price: Price of one unit. ``Decimal``, ``int`` or a numeric ``str``
            are accepted and stored as ``Decimal``. A ``float`` raises
            ``TypeError`` (binary floats cannot represent cents exactly); a
            negative or non-numeric price raises ``ValueError``.
        quantity: Units ordered. Must be an ``int`` of at least 1. Zero or a
            negative number raises ``ValueError``; any value that is not an
            ``int`` (``float``, ``str``, ``bool``, ``None``...) raises
            ``TypeError``.
        currency: ISO 4217 code. All lines of one order share a currency.

    Raises:
        TypeError: If ``unit_price`` or ``quantity`` has an unsupported type.
        ValueError: If ``sku`` is blank or a value is out of range.
    """

    sku: str
    name: str
    unit_price: Decimal
    quantity: int
    currency: str = DEFAULT_CURRENCY

    def __post_init__(self) -> None:
        if not isinstance(self.sku, str) or not self.sku.strip():
            raise ValueError("sku must be a non-empty string")
        # Normalise the price so the rest of the package only ever sees Decimal.
        object.__setattr__(self, "unit_price", _parse_price(self.unit_price))
        # bool is a subclass of int, so it has to be excluded explicitly.
        if isinstance(self.quantity, bool) or not isinstance(self.quantity, int):
            raise TypeError(
                f"quantity must be an int, not {type(self.quantity).__name__}"
            )
        if self.quantity < 1:
            raise ValueError(f"quantity must be at least 1, got {self.quantity}")


def _parse_price(value: object) -> Decimal:
    """Convert an accepted ``unit_price`` input to ``Decimal`` (see :class:`LineItem`)."""
    if isinstance(value, (bool, float)) or not isinstance(value, (Decimal, int, str)):
        raise TypeError(
            f"unit_price must be a Decimal, int or numeric str, not {type(value).__name__}"
        )
    try:
        price = Decimal(value)
    except InvalidOperation:
        raise ValueError(f"unit_price is not a number: {value!r}") from None
    if not price.is_finite() or price < 0:
        raise ValueError(f"unit_price must be a non-negative amount, got {value!r}")
    return price
