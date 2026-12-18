#!/usr/bin/env bash
# dev-tools/artefact/tests/test.sh
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
art="$here/../bin/artefact"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
pass=0 fail=0
ok() { pass=$((pass + 1)); printf '  ok   %s\n' "$1"; }
bad() { fail=$((fail + 1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check() { [ "$2" = "$3" ] && ok "$1" || bad "$1" "expected [$3] got [$2]"; }
contains() { case "$2" in *"$1"*) ok "$3" ;; *) bad "$3" "no '$1' in: $2" ;; esac; }
run() { out=$("$art" "$@" 2>"$tmp/err"); code=$?; err=$(cat "$tmp/err"); }
repo() { rm -rf "$tmp/r"; mkdir -p "$tmp/r"; git -C "$tmp/r" init -q; cd "$tmp/r" || exit 1; }
py_paths() { PYTHONPATH="$here/.." python3 -c 'from artefact import paths
print(paths.plans_dir()); print(paths.sdd_dir()); print(paths.seal_name())'; }

repo
out=$(py_paths)
check "default plans path" "$(sed -n '1p' <<<"$out")" "$(pwd -P)/.ai/plans"
check "default sdd path" "$(sed -n '2p' <<<"$out")" "$(pwd -P)/.ai/sdd"
check "default seal name" "$(sed -n '3p' <<<"$out")" "SEAL.sha256"

repo
printf 'plans = notes/plans\nsdd = notes/sdd\nseal = CHECKSUMS\n' > .ai-paths
out=$(py_paths)
check "file plans path" "$(sed -n '1p' <<<"$out")" "$(pwd -P)/notes/plans"
check "file sdd path" "$(sed -n '2p' <<<"$out")" "$(pwd -P)/notes/sdd"
check "file seal name" "$(sed -n '3p' <<<"$out")" "CHECKSUMS"

repo
printf 'plans = notes/plans\n' > .ai-paths
out=$(QUEUE_PLANS_DIR="$tmp/envplans" py_paths)
check "environment beats file" "$(sed -n '1p' <<<"$out")" "$tmp/envplans"

repo
mkdir -p "$tmp/bin"
printf '#!/usr/bin/env bash\nprintf "QUEUE_PLANS_DIR=/fake/plans\\nAI_SDD_DIR=/fake/sdd\\nQUEUE_SEAL_FILE=FAKE.SHA\\n"\n' > "$tmp/bin/ai-path"
chmod +x "$tmp/bin/ai-path"
out=$(PATH="$tmp/bin:$PATH" py_paths)
check "ai-path plans env" "$(sed -n '1p' <<<"$out")" "/fake/plans"
check "ai-path sdd env" "$(sed -n '2p' <<<"$out")" "/fake/sdd"
check "ai-path seal env" "$(sed -n '3p' <<<"$out")" "FAKE.SHA"

mkdir -p "$tmp/plain"; cd "$tmp/plain" || exit 1
out=$(PYTHONPATH="$here/.." python3 -c 'from artefact import paths
try:
    paths.plans_dir()
except paths.Refused as error:
    print(error)')
contains "not inside a git repository" "$out" "a relative path outside a repo is refused"

repo
out=$("$art" --version); check "version exits 0" "$?" "0"
check "version prints package version" "$out" "$(PYTHONPATH="$here/.." python3 -c 'from artefact import __version__; print(__version__)')"
run --help
contains "plan" "$out" "help names plan"
run plan create --name demo
check "create exits 0" "$code" "0"
pdir=$(sed -n '1p' <<<"$out")
check "create prints index path" "$(sed -n '2p' <<<"$out")" "$pdir/00-index.md"
contains "demo" "$pdir" "created directory uses the slug"
[[ "$(basename "$pdir")" =~ ^[0-9]{4}-[0-9]{2}-[0-9]{2}-[0-9]{6}-demo$ ]] && ok "created directory basename has timestamp-slug separator" || bad "created directory basename has timestamp-slug separator" "basename: $(basename "$pdir")"
[ -d "$pdir" ] && ok "plan directory exists" || bad "plan directory exists"
[ ! -e "$pdir/00-index.md" ] && ok "create writes no index" || bad "create writes no index"
run plan create --name Bad_Name
check "invalid slug exits 1" "$code" "1"
contains "lowercase letters, digits, and hyphens" "$err" "invalid slug names allowed characters"
out=$(PYTHONPATH="$here/.." python3 - <<'PY'
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from artefact import paths, plan
out, err = StringIO(), StringIO()
with redirect_stdout(out), redirect_stderr(err):
    first = plan.create("demo", now="2026-01-02-030405")
    second = plan.create("demo", now="2026-01-02-030405")
print(first, second)
expected = paths.plans_dir() / "2026-01-02-030405-demo"
print(expected.name if expected.is_dir() else f"missing:{expected.name}")
print(err.getvalue())
PY
)
check "first fixed-time create succeeds" "$(sed -n '1p' <<<"$out")" "0 1"
check "fixed-time create uses timestamp-slug name" "$(sed -n '2p' <<<"$out")" "2026-01-02-030405-demo"
contains "exists" "$out" "duplicate fixed-time create names the collision"
mkdir -p "$tmp/plain"; cd "$tmp/plain"
run plan create --name demo
check "create outside repo exits 2" "$code" "2"
contains "not inside a git repository" "$err" "outside repo names the reason"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
