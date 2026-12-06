# Fix the Order Pricing Module

## Context

You have just joined the team that owns checkout for a small online coffee
equipment shop. The `pricing` package turns a shopping cart into an invoice:
it prices each line, applies discount rules and produces the totals that are
charged to the customer.

Since the last release, support and finance have reported problems:

- A customer whose cart came to **exactly 100.00** did not get the bulk discount.
- The checkout page **crashes** when a customer empties their cart.
- The warehouse received an order line with a **quantity of 0**.
- A finance reviewer says **some amounts on invoices look wrong** and asked us
  to double-check the money handling.

These are the symptoms people noticed. There may be other defects in the
same code, and the public tests do not cover every one of them.

## Your task

Inspect the code, find the defects and make the **smallest reasonable fixes**
without breaking behaviour that is already correct.

## Requirements

- Line totals and order totals must be calculated correctly.
- Discount rules must apply only when their conditions are met.
- Empty input and invalid quantities must be handled safely (as documented).
- Keep the documented function signatures and return types unchanged. Other
  code calls `LineItem(...)`, `line_total(item)`, `apply_discounts(...)`,
  `calculate_order(items, rules=...)` and `to_money(value)`.
- The docstrings in `pricing/` describe the intended behaviour and are the
  source of truth. Business rules in short:
  - All money is `Decimal` with exactly two decimal places. Rounding to cents
    is **half-up** (`2.505` becomes `2.51`).
  - `BULK10` gives 10% off orders of **100.00 or more**. Coupons have a
    minimum spend. The discount can never push a total below `0.00`.
  - A `LineItem` quantity must be an `int` of at least 1: `0` or negative
    values raise `ValueError`, and non-integers raise `TypeError`.
  - An empty order is valid and produces a zero invoice.

## Files

| Path | What it does |
|---|---|
| `pricing/models.py` | `LineItem` and its input validation |
| `pricing/money.py` | `to_money()`: rounding to cents |
| `pricing/discounts.py` | Discount rules (`BULK10`, coupons) |
| `pricing/calculator.py` | `line_total()`, `apply_discounts()`, `calculate_order()` |
| `main.py` | Prints sample invoices, handy for eyeballing results |
| `tests/test_pricing.py` | Public tests (read-only) |

## How to run

- **Run** executes `python main.py` and prints a few sample invoices plus
  some input-validation checks. Compare them with the business rules above.
- **Test** executes `python -m pytest` on the public tests in `tests/`.
- In a terminal the same commands work: `python main.py` and `python -m pytest`.

`tests/` and `pytest.ini` are read-only. If you want extra checks while
debugging, put them in your own file (for example `scratch_test.py`) and
run it with `python -m pytest scratch_test.py`.

## Acceptance criteria

- Existing valid scenarios still produce the same results.
- The defective scenarios are corrected.
- Edge cases (empty orders, invalid quantities and types, rounding, discount
  thresholds) behave as documented.
- All public tests pass. Your submission is also checked against additional
  evaluator tests that are not shown here.
