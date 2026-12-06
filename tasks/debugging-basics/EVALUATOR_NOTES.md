# Evaluator notes: debugging-basics

Reviewer-only. Do not share with candidates.

## Planted defects

| # | Defect | Location | Fix | Caught by |
|---|---|---|---|---|
| 1 | Discount threshold uses `>` instead of `>=`; an order of exactly 100.00 gets no `BULK10` | `pricing/discounts.py`, `PercentOffOverThreshold.amount_for` | `if subtotal >= self.min_subtotal:` | Public `test_bulk_discount_applies_at_exactly_the_threshold`; hidden `test_hidden_bulk_discount_threshold_is_inclusive[100.00-...]`, `test_hidden_custom_threshold_rule_is_inclusive` |
| 2 | `to_money` rounds through `float` and `round()`: binary-float error plus banker's rounding (`2.505 -> 2.5`, `0.125 -> 0.12`), and it drops trailing zeros (`5 -> 5.0`) | `pricing/money.py`, `to_money` | `return Decimal(value).quantize(CENT, rounding=ROUND_HALF_UP)` | Hidden only: `test_hidden_to_money_rounds_half_up_to_exactly_two_places`, `test_hidden_line_and_discount_amounts_round_half_up` |
| 3 | Mutable default argument `applied: list[str] = []`: discount codes leak into every later order (and earlier `OrderSummary` objects share that list) | `pricing/calculator.py`, `apply_discounts` | `applied: list[str] \| None = None` and `if applied is None: applied = []`. Keep the parameter so the documented signature is preserved | Hidden only: `test_hidden_discount_codes_do_not_leak_between_orders` (and `test_hidden_empty_order_...` asserts `applied_discounts == []`) |
| 4 | Empty order crashes with `IndexError` on `items[0].currency` | `pricing/calculator.py`, `calculate_order` | `currency = items[0].currency if items else DEFAULT_CURRENCY` (or an early return of a zero summary) | Public `test_empty_order_produces_a_zero_invoice`; hidden `test_hidden_empty_order_is_a_zero_invoice_in_default_currency` |
| 5 | Quantity validation is `< 0` (0 allowed) and has no type check (`1.5`, `2.0`, `True` accepted) | `pricing/models.py`, `LineItem.__post_init__` | `TypeError` if `isinstance(q, bool) or not isinstance(q, int)`; `ValueError` if `q < 1` | Public `test_zero_quantity_is_rejected`; hidden `test_hidden_non_positive_quantity_raises_value_error[0]`, `test_hidden_invalid_input_types_raise_type_error[qty-float, qty-whole-float, qty-bool]` |

Public tests reveal defects 1, 4 and 5 (the zero-quantity part). Defects 2 and 3, and the type half of 5, are caught only by hidden tests. All of them are described in docstrings, and `main.py` output gives visible clues:
amounts print as `298.0`/`16.7`, order #1002 lists `BULK10` with a zero discount, and order #1005 shows `-2.50` where 15% of 16.70 is 2.505, which should round to 2.51.

Hidden tests that already pass on the starter guard existing correct behaviour: negative quantities, float/None unit price, mixed currencies, the 99.99 and 100.10 threshold cases, and multi-line totals.

## Test counts

- Public: 11 tests in `tests/test_pricing.py`; 3 fail on the starter.
- Hidden: 10 test functions (25 cases with parametrisation) in `hidden_tests/test_hidden_pricing.py`; 14 cases fail on the starter.

## What good looks like

- Minimal, targeted diffs in the four `pricing/` modules. No rewrite, and no signature changes.
- Uses `Decimal.quantize(..., ROUND_HALF_UP)` and does not keep any `float` in the money path.
- Recognises the mutable-default pitfall and keeps the `applied` parameter.
- Rejects `bool` explicitly, because `bool` is a subclass of `int`.
- Bonus: adds their own regression tests in a scratch file, or explains each fix in the submission notes.

## Red flags

- Changes tests or tries to work around them (the `tests/` folder is protected).
- "Fixes" rounding by special-casing the values seen in `main.py`.
- Removes the currency check or the coupon/negative-total cap.
- Catches `IndexError` and silently returns `None` for empty orders.
