#!/usr/bin/env bash
# build_recovery_fixture.sh <target-dir>
set -euo pipefail
G="git -c user.name=dev -c user.email=dev@example.com"
d="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
root="$(cd "$(dirname "$0")/../../../../.." && pwd)"
rm -rf "$d"; mkdir -p "$d/bin" "$d/.ai/specs"
printf '#!/usr/bin/env bash\nexec python3 "%s/dev-tools/work-queue/tests/fake_gh.py" "$@"\n' "$root" > "$d/bin/gh"
chmod +x "$d/bin/gh"
cat > "$d/state.json" <<'J'
{"labels":[],"issues":[{"number":33,"state":"OPEN","title":"quota work","body":"## Outcome\n\nShip the quota limit.\n\n## Boundary\n\nOne plan.\n","labels":["agent:build","kind:task","priority:normal"],"assignees":["chew-test"],"comments":[{"id":1,"body":"<!-- spec: quota -->\n\n## Problem Statement\n\nThe quota module accepts work past the limit.\n","author":"chew-test"}]}],"next":100}
J
export FAKEGH_STATE="$d/state.json"
export PATH="$d/bin:$PATH"
(cd "$d" && "$root/dev-tools/work-queue/bin/work-queue" init >/dev/null)
cat > "$d/.ai/specs/2026-12-05-quota-design.md" <<'M'
---
topic: quota
status: ready
gate: passed
repo: o/r
issue: 33
revision: 1
base: abc123
touches: []
---

## Problem Statement

The quota module accepts work past the limit.
M
$G -C "$d" init -q -b main
$G -C "$d" add -A
$G -C "$d" commit -qm "recovery fixture"
echo "built recovery fixture at $d"
