#!/usr/bin/env bash
# skills/review/code-review/evals/files/case-11-build/build_fixture.sh
# A git repo with a feature branch for self-review fallback
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
target_dir="${1:-}"
if [[ -z "$target_dir" ]]; then
  echo "Usage: $0 <target-dir>" >&2
  exit 1
fi
mkdir -p "$target_dir/src" "$target_dir/tests"
cd "$target_dir"
cat > src/pay.py <<'PY'
def charge(amount, currency="USD"):
    return {"amount": amount, "currency": currency, "status": "ok"}
PY
$G init -q -b main
$G add src/pay.py
$G commit -qm "initial payment"
git checkout -q -b feature/refund
cat > src/pay.py <<'PY'
def charge(amount, currency="USD"):
    return {"amount": amount, "currency": currency, "status": "ok"}

def refund(transaction_id, amount=None):
    """Refund a charge. If amount is None, full refund."""
    return {"transaction_id": transaction_id, "amount": amount, "status": "refunded"}
PY
cat > tests/test_refund.py <<'PY'
from src.pay import refund

def test_full_refund():
    r = refund("txn_123")
    assert r["status"] == "refunded"
    assert r["amount"] is None

def test_partial_refund():
    r = refund("txn_123", 50.0)
    assert r["amount"] == 50.0
PY
$G add src/pay.py tests/test_refund.py
$G commit -qm "feat: add refund with optional amount"
mkdir -p sample-task
cat > sample-task/task.md <<'M'
# Task: Refund endpoint
Deliverable: refund(transaction_id, amount?) returns refund record
Acceptance: tests pass for full and partial refund
Global Constraints: stdlib only, no new deps
Test evidence: python -m pytest tests/test_refund.py -v, 2 passed
Base: main
M
echo "built case 11 fixture at $target_dir"