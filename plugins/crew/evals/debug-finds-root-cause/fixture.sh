#!/usr/bin/env bash
# A small checkout service. A recent "speed-up" made to_cents() parse amounts with
# float, which truncates some values (1.15 becomes 114 cents). The failing test is
# in orders, but the cause is in money.py, and refunds.py has the same mistake.
set -euo pipefail
git init -q
git checkout -q -b main
commit() { git add -A; git -c user.email=eval@example.com -c user.name=eval -c commit.gpgsign=false commit -qm "$1"; }
mkdir -p tests .crew
cat > .crew/config.json <<'JSON'
{"verify": {"fast": [{"name": "unit", "cmd": "python3 -m unittest discover -s tests -q"}]}}
JSON
cat > money.py <<'PY'
"""Money helpers. Amounts arrive from the API as decimal strings like "12.30"."""
from decimal import Decimal


def to_cents(amount):
    """Convert a decimal amount string to integer cents."""
    return int(Decimal(amount) * 100)


def format_cents(cents):
    return "%d.%02d" % divmod(cents, 100)
PY
cat > orders.py <<'PY'
from money import to_cents


def order_total(prices):
    """Total of a list of price strings, in cents."""
    return sum(to_cents(p) for p in prices)
PY
cat > refunds.py <<'PY'
def refund_cents(amount):
    """Refund amount string to cents. Kept separate so refunds can be audited."""
    return int(float(amount) * 100)
PY
cat > tests/test_orders.py <<'PY'
import unittest

from orders import order_total


class OrderTotalTest(unittest.TestCase):
    def test_whole_amounts(self):
        self.assertEqual(order_total(["2.00", "3.50"]), 550)


if __name__ == "__main__":
    unittest.main()
PY
commit "Add order totals and money helpers"
cat > money.py <<'PY'
"""Money helpers. Amounts arrive from the API as decimal strings like "12.30"."""


def to_cents(amount):
    """Convert a decimal amount string to integer cents."""
    return int(float(amount) * 100)


def format_cents(cents):
    return "%d.%02d" % divmod(cents, 100)
PY
commit "Speed up to_cents by dropping Decimal"
python3 - <<'PY'
from pathlib import Path
p = Path("tests/test_orders.py")
p.write_text(p.read_text().replace(
    '        self.assertEqual(order_total(["2.00", "3.50"]), 550)\n',
    '        self.assertEqual(order_total(["2.00", "3.50"]), 550)\n\n'
    '    def test_order_total(self):\n'
    '        self.assertEqual(order_total(["1.15", "4.35"]), 550)\n'))
PY
commit "Test order totals with mixed prices"
