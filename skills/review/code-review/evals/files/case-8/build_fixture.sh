#!/usr/bin/env bash
set -euo pipefail

target_dir="${1:-}"
if [[ -z "$target_dir" ]]; then
  echo "Usage: $0 <target-dir>" >&2
  exit 1
fi

mkdir -p "$target_dir"
cd "$target_dir"

git init -q
git config user.email "fixture@example.com"
git config user.name "Fixture User"

mkdir -p src tests

cat > src/calc.py <<'EOF'
def sign(n):
    return 1 if n > 0 else -1
EOF

cat > tests/test_calc.py <<'EOF'
from src.calc import sign


def test_positive():
    assert sign(3) == 1
EOF

git add src/calc.py tests/test_calc.py
git commit -q -m "Add sign function with positive test"

git status --short
