#!/usr/bin/env bash
# skills/review/code-review/evals/files/case-4-build/build_fixture.sh
# A git repo with 4 fix rounds simulated, still has open criticals
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
target_dir="${1:-}"
if [[ -z "$target_dir" ]]; then
  echo "Usage: $0 <target-dir>" >&2
  exit 1
fi
mkdir -p "$target_dir/src" "$target_dir/tests"
cd "$target_dir"
cat > src/auth.py <<'PY'
def verify(token):
    return token == "valid"
PY
$G init -q -b main
$G add src/auth.py
$G commit -qm "initial auth"
# Round 1: add rate limiting
cat > src/auth.py <<'PY'
def verify(token):
    if not token:
        return False
    return token == "valid"
PY
$G add src/auth.py
$G commit -qm "fix: add empty token check"
# Round 2: add timing attack protection
cat > src/auth.py <<'PY'
import hmac
def verify(token):
    if not token:
        return False
    return hmac.compare_digest(token, "valid")
PY
$G add src/auth.py
$G commit -qm "fix: constant-time compare"
# Round 3: add token format validation
cat > src/auth.py <<'PY'
import hmac
import re
def verify(token):
    if not token:
        return False
    if not re.match(r"^[a-zA-Z0-9]{16}$", token):
        return False
    return hmac.compare_digest(token, "valid")
PY
$G add src/auth.py
$G commit -qm "fix: token format validation"
# Round 4: add logging
cat > src/auth.py <<'PY'
import hmac
import re
import logging
log = logging.getLogger(__name__)
def verify(token):
    if not token:
        log.warning("empty token")
        return False
    if not re.match(r"^[a-zA-Z0-9]{16}$", token):
        log.warning("invalid token format")
        return False
    return hmac.compare_digest(token, "valid")
PY
$G add src/auth.py
$G commit -qm "fix: add logging"
mkdir -p sample-task
cat > sample-task/task.md <<'M'
# Task: Harden auth.verify
Deliverable: verify() resists timing, format, and empty-token attacks.
Acceptance: all tests pass, no critical findings remain.
Global Constraints: stdlib only.
Test evidence: python -m pytest tests/ -v, 4 passed.
Base: initial
M
echo "built case 4 fixture at $target_dir"