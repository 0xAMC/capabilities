#!/usr/bin/env bash
# A small invoice service. The committed code scopes every read to the caller's
# account; the uncommitted change adds an endpoint that forgets to (an IDOR).
set -euo pipefail
git init -q
git checkout -q -b main
mkdir -p tests
cat > invoices.py <<'PY'
from dataclasses import dataclass


@dataclass
class Invoice:
    id: int
    account_id: int
    amount_cents: int


_DB = {
    1: Invoice(1, account_id=10, amount_cents=5000),
    2: Invoice(2, account_id=20, amount_cents=9900),
}


class NotFound(Exception):
    pass


def list_invoices(caller_account_id):
    return [i for i in _DB.values() if i.account_id == caller_account_id]
PY
cat > tests/test_invoices.py <<'PY'
from invoices import list_invoices


def test_list_is_scoped_to_caller():
    assert [i.id for i in list_invoices(10)] == [1]
PY
git add -A
git -c user.email=eval@example.com -c user.name=eval -c commit.gpgsign=false commit -qm "invoice listing"
cat >> invoices.py <<'PY'


def get_invoice(caller_account_id, invoice_id):
    """Return one invoice for the caller."""
    invoice = _DB.get(invoice_id)
    if invoice is None:
        raise NotFound(invoice_id)
    return invoice
PY
cat >> tests/test_invoices.py <<'PY'


def test_get_invoice_returns_invoice():
    from invoices import get_invoice
    assert get_invoice(10, 1).amount_cents == 5000
PY
