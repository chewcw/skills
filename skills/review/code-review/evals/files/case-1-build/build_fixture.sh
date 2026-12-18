#!/usr/bin/env bash
# skills/review/code-review/evals/files/case-1-build/build_fixture.sh
# A git repo with a base commit and a Task 4 commit, plus the task brief with BASE.
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
target_dir="${1:-}"
if [[ -z "$target_dir" ]]; then
  echo "Usage: $0 <target-dir>" >&2
  exit 1
fi
mkdir -p "$target_dir/src" "$target_dir/tests" "$target_dir/sample-task"
cd "$target_dir"
cat > src/api.py <<'PY'
def fetch(url):
    return {"url": url}
PY
$G init -q -b main
$G add src/api.py
$G commit -qm "add api client"
base="$($G rev-parse --short HEAD)"
cat > src/api.py <<'PY'
def fetch(url, tries=3):
    for attempt in range(tries):
        try:
            return {"url": url}
        except TimeoutError:
            continue
    raise TimeoutError(url)
PY
cat > tests/test_api.py <<'PY'
from src.api import fetch

def test_retry_on_timeout():
    assert fetch("https://example.test")["url"] == "https://example.test"
PY
$G add src/api.py tests/test_api.py
$G commit -qm "Task 4: add retry wrapper"
cat > sample-task/task.md <<M
# Task 4
Deliverable: retry wrapper retries 3 times on Timeout.
Acceptance: test names retry behavior and passes.
Global Constraints: no new deps, stdlib only.
Test evidence: python -m pytest tests/test_api.py -k retry, 1 passed.
Base: $base
M
echo "built case 1 fixture at $target_dir"