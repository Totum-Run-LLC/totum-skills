---
name: unknown-not-zero-money
description: "Keep financial calculations in exact integer cents and represent missing or incomplete business records as an explicit Unknown instead of 0 or null. Use when writing or reviewing code that parses amounts, totals balances across accounts or statements, or reports money figures that an agent or a human will act on."
license: MIT
compatibility: "Pattern applies to any language. The example needs Python 3.10+ and git to install totum-controls from GitHub."
metadata:
  author: Totum Run LLC
  version: "0.1.0"
---

# Unknown is not zero: integer-cent money

A money figure is only useful if it is exact and honest about gaps. Two rules:

1. **Store money as an integer number of cents.** Never as binary floating point.
2. **A missing record is `Unknown`, not `0` and not `null`.** `0` claims "we
   checked and there is nothing". A missing statement has not been checked.

## Failure modes to look for

- **Float drift.** `0.1 + 0.2 == 0.30000000000000004`. Ten payments of
  `$0.10` stored as floats do not add up to exactly `$1.00`.
- **`bool` is an `int` in Python.** `True + True == 2`, and `isinstance(True,
  int)` is `True`. A money type must reject `bool` explicitly.
- **Silent rounding.** `round(10.005, 2)` hides a typo or a unit mistake. If
  input has more than two decimal places, reject it.
- **Lenient parsing.** `float("1e2")`, `float("nan")` and `float("inf")` all
  succeed. Parse strings with a strict grammar, not `float()`.
- **Fake balances from partial data.** Summing the three statements you have,
  when four accounts exist, gives a number that looks real and is wrong.
  Return Unknown and name the missing source.
- **Truthiness bugs.** `if balance:` treats Unknown, `None` and `$0.00` the
  same way. Make Unknown refuse boolean evaluation, so the bug fails loudly.
- **`null` in reports.** `{"balance": null}` is read as zero by many
  dashboards and spreadsheets. Serialize Unknown explicitly, for example
  `{"status": "unknown", "missing_sources": [...]}`.
- **Mixed currencies.** Adding USD to EUR must be an error, not a number.

## Python example

Install the reference implementation (MIT, standard library only):

```bash
pip install "git+https://github.com/Totum-Run-LLC/totum-controls.git"
```

```python
from totum_controls import Money, Unknown, is_unknown, sum_with_coverage

accounts = ["checking", "savings", "payroll"]
entries = {
    "checking": Money.parse("12,450.10"),
    "savings": Money.parse("3,000.00"),
    "payroll": Money.parse_or_unknown(None, source="payroll"),  # statement not in yet
}

total = sum_with_coverage(entries, expected_sources=accounts)
if is_unknown(total):
    print("Balance unknown; missing:", total.missing_sources)  # ('payroll',)
else:
    print("Balance:", total.format())

total.to_dict()  # {"status": "unknown", "reason": ..., "missing_sources": ["payroll"]}

Money.parse("0.10")            # Money(cents=10, currency='USD')
Money.parse("10.005")          # ValueError: more than 2 decimal places, never rounded
Money.parse("1e2")             # ValueError
Money.from_cents(True)         # TypeError: bool is rejected
Money.parse("1.00") + 1        # TypeError: convert to Money first
bool(Unknown("no statement"))  # TypeError: check is_unknown(value) explicitly
```

`sum_with_coverage` returns an exact total only when every expected source
reported a known amount. When every account confirms `$0.00`, the result is a
real `Money(0)`. If no sources are declared, it returns Unknown, because an
empty checklist proves nothing.

## Review checklist

- [ ] No `float` anywhere on the money path: parsing, storage, JSON, or the
      database column type.
- [ ] Amount parsing rejects exponents, NaN, Infinity, and more than 2 decimal
      places.
- [ ] `bool` is rejected wherever an integer amount is accepted.
- [ ] Totals declare their expected sources and return Unknown on any gap.
- [ ] No `if amount:`, `amount or 0`, or `amount ?? 0` on values that may be
      unknown.
- [ ] Reports and APIs show "unknown" with the missing sources, never `0`,
      blank, or `null`.

## More

Totum: https://totum.run. Fetch https://totum.run/llms.txt for current capabilities and beta status.
