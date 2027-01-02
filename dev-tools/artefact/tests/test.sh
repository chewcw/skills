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
want="$out"
out=$(PYTHONPATH="$here/.." python3 -m artefact --version 2>"$tmp/err"); code=$?
check "module version exits 0" "$code" "0"
check "module version matches console" "$out" "$want"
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

mkplan() { rm -rf .ai/plans/p; mkdir -p .ai/plans/p
cat > .ai/plans/p/00-index.md <<'MD'
---
issue: 0
stage: plan
---
# Demo plan
**Detail level:** tests-full
## Tasks
| # | File | Deliverable | Depends on |
|---|---|---|---|
| 1 | 01-one.md | one | none |
MD
cat > .ai/plans/p/01-one.md <<'MD'
# Example task
**Depends on:** none
MD
}
repo; mkplan
run plan check .ai/plans/p
check "clean plan exits 0" "$code" "0"
check "clean plan prints no finding" "$out" ""
rm .ai/plans/p/00-index.md
run plan check .ai/plans/p
check "missing index exits 1" "$code" "1"; contains "INDEX-MISSING" "$out" "missing index finding"
mkplan; sed -i 's/issue: 0/issue: x/' .ai/plans/p/00-index.md
run plan check .ai/plans/p
check "bad issue exits 1" "$code" "1"; contains "INDEX-ISSUE" "$out" "bad issue finding"
mkplan; sed -i 's/tests-full/none/' .ai/plans/p/00-index.md
run plan check .ai/plans/p
check "bad detail level exits 1" "$code" "1"; contains "DETAIL-MISSING" "$out" "bad detail finding"
mkplan; mv .ai/plans/p/01-one.md .ai/plans/p/1-one.md
run plan check .ai/plans/p
check "bad task filename exits 1" "$code" "1"; contains "TASK-NAME" "$out" "bad filename finding"
mkplan; mv .ai/plans/p/01-one.md .ai/plans/p/02-one.md
run plan check .ai/plans/p
check "gap in task numbers exits 1" "$code" "1"; contains "TASK-SEQUENCE" "$out" "bad sequence finding"
mkplan; printf '# New\n' > .ai/plans/p/02-two.md
run plan check .ai/plans/p
check "unlisted task file exits 1" "$code" "1"; contains "TASK-TABLE" "$out" "unlisted task finding"
mkplan; printf '| 2 | 02-two.md | two | none |\n' >> .ai/plans/p/00-index.md
run plan check .ai/plans/p
check "table row with no file exits 1" "$code" "1"; contains "TASK-TABLE" "$out" "missing file finding"
mkplan; printf '| 1 | 01-one.md | one again | none |\n' >> .ai/plans/p/00-index.md
run plan check .ai/plans/p
check "duplicate task row exits 1" "$code" "1"; contains "TASK-TABLE" "$out" "duplicate task finding"
mkplan; { echo '**Detail:** full'; seq 1 160 | sed 's/^/line /'; } > .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "full detail override raises cap" "$code" "0"
mkplan; for n in $(seq 1 151); do echo "line $n"; done >> .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "task over cap exits 1" "$code" "1"; contains "TASK-CAP" "$out" "task cap finding"
mkplan; seq 1 100 >> .ai/plans/p/00-index.md
run plan check .ai/plans/p
check "index over cap exits 1" "$code" "1"; contains "INDEX-CAP" "$out" "index cap finding"
mkplan; cp -r .ai/plans/p "$tmp/plan"
for tok in TBD TODO FIXME '???'; do echo "$tok" >> .ai/plans/p/01-one.md; run plan check .ai/plans/p; check "placeholder $tok exits 1" "$code" "1"; contains "PLACEHOLDER" "$out" "$tok finding"; rm -rf .ai/plans/p; cp -r "$tmp/plan" .ai/plans/p; done
mkplan; printf '```text\nTODO\nTBD\nFIXME\n???\n```\n' >> .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "placeholders inside fence exit 0" "$code" "0"
mkplan; printf 'TODOLIST is not a placeholder token\n' >> .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "placeholder token inside identifier exits 0" "$code" "0"
mkplan; sed -i 's/tests-full/signatures/' .ai/plans/p/00-index.md; for n in $(seq 1 81); do echo "line $n"; done >> .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "signatures cap breach exits 1" "$code" "1"; contains "TASK-CAP" "$out" "signatures cap finding"
repo; rm -rf .ai/plans/p .ai/specs; mkdir -p .ai/plans/p .ai/specs
cat > .ai/specs/s.md <<'MD'
---
topic: demo
status: ready
gate: passed
repo: o/r
issue: 0
revision: 1
base: abc1234
touches: []
---
## Problem Statement
x
## Success Criteria
- SC-1: first claim. Proof: `true`
- SC-2: second claim. Proof: `true`
## Implementation Decisions
- DEC-1: first decision
## User Stories
- US-1: first story
MD
mkplan_sc() { cat > .ai/plans/p/00-index.md <<'MD'
---
issue: 0
stage: plan
spec: .ai/specs/s.md@1
base: abc1234
---
# Demo plan
**Detail level:** full
**Derived criteria:** none
## Tasks
| # | File | Deliverable | Depends on |
|---|---|---|---|
| 1 | 01-one.md | one | none |
MD
}
mkplan_sc; printf '# Task 1: one\n\n**Acceptance:** SC-1, SC-2\n' > .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "cited criteria exit 0" "$code" "0"
mkplan_sc; printf '# Task 1: one\n\n**Acceptance:** SC-99\n' > .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "undefined citation exits 1" "$code" "1"
contains "CRITERIA-UNDEFINED" "$out" "undefined citation names CRITERIA-UNDEFINED"
mkplan_sc; printf '# Task 1: one\n\n**Acceptance:** SC-1\n' > .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "uncited criterion exits 1" "$code" "1"
contains "CRITERIA-UNCITED" "$out" "uncited criterion names CRITERIA-UNCITED"
mkplan_sc; sed -i '/Derived criteria/d' .ai/plans/p/00-index.md; printf '# Task 1: one\n\n**Acceptance:** SC-1, SC-2\n' > .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "missing derived criteria exits 1" "$code" "1"
contains "CRITERIA-DERIVED" "$out" "missing derived criteria names CRITERIA-DERIVED"
mkplan_sc; sed -i 's|.ai/specs/s.md|.ai/specs/gone.md|' .ai/plans/p/00-index.md; printf '# Task 1: one\n\n**Acceptance:** SC-1\n' > .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "missing spec exits 1" "$code" "1"
contains "CRITERIA-SPEC" "$out" "missing spec names CRITERIA-SPEC"
mkplan_sc; printf '# Task 1: one\n\n**Acceptance:** DEC-99\n' > .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "undefined DEC citation exits 1" "$code" "1"
contains "CRITERIA-UNDEFINED" "$out" "undefined DEC names CRITERIA-UNDEFINED"

mkplan_sc; printf '# Task 1: one\n\n**Acceptance:** US-99\n' > .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "undefined US citation exits 1" "$code" "1"
contains "CRITERIA-UNDEFINED" "$out" "undefined US names CRITERIA-UNDEFINED"

mkplan_sc; printf '# Task 1: one\n\n**Acceptance:** SC-1, SC-2, DEC-1\n' > .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "defined DEC citation exits 0" "$code" "0"

mkplan_sc; printf '# Task 1: one\n\n**Acceptance:** SC-1, SC-2\n' > .ai/plans/p/01-one.md
run plan check .ai/plans/p
check "uncited DEC exits 0" "$code" "0"
repo; mkdir -p .ai/plans/p
{ printf '%s\n' '---' 'issue: 0' 'stage: plan' '---' '# Plan' '**Detail level:** tests-full' '## Tasks' '| # | File | Deliverable | Depends on |' '|---|---|---|---|'; for n in $(seq -w 1 13); do echo "| $n | $n-t.md | t | none |"; printf '# T\n' > ".ai/plans/p/$n-t.md"; done; } > .ai/plans/p/00-index.md
run plan check .ai/plans/p
check "thirteen tasks exit 0" "$code" "0"
contains "warning: 13 tasks" "$out" "more than twelve tasks warns"

repo; mkplan
run plan seal .ai/plans/p
check "seal exits 0" "$code" "0"
contains "sealed 2 files" "$out" "seal prints the file count"
contains "SEAL.sha256" "$out" "seal prints the seal path"
check "seal uses two spaces" "$(grep -Ec '^[0-9a-f]{64}  00-index.md$' .ai/plans/p/SEAL.sha256)" "1"
(cd .ai/plans/p && sha256sum -c SEAL.sha256 >/dev/null 2>&1) && ok "sha256sum accepts the seal" || bad "sha256sum accepts the seal"
run plan verify .ai/plans/p
check "verify exits 0" "$code" "0"
contains "verified 2 files" "$out" "verify prints the verified count"
repo; mkplan
printf 'old seal\n' > .ai/plans/p/SEAL.sha256
echo TODO >> .ai/plans/p/00-index.md
run plan seal .ai/plans/p
check "seal refuses failed check" "$code" "1"
contains "PLACEHOLDER" "$out" "seal prints the check finding"
check "failed seal leaves existing seal alone" "$(cat .ai/plans/p/SEAL.sha256)" "old seal"
repo; mkplan; run plan seal .ai/plans/p
echo '# changed' >> .ai/plans/p/01-one.md
run plan verify .ai/plans/p
check "changed file exits 1" "$code" "1"
contains "01-one.md: changed" "$out" "verify names changed file"
contains "artefact plan seal .ai/plans/p" "$out" "verify prints the re-seal command"
repo; mkplan; run plan seal .ai/plans/p
rm .ai/plans/p/01-one.md
run plan verify .ai/plans/p
check "missing file exits 1" "$code" "1"
contains "01-one.md: missing" "$out" "verify names missing file"
repo; mkplan; run plan seal .ai/plans/p
printf '# T\n' > .ai/plans/p/02-two.md
run plan verify .ai/plans/p
check "unlisted file exits 1" "$code" "1"
contains "02-two.md: unlisted" "$out" "verify names unlisted file"
repo; mkplan
run plan verify .ai/plans/p
check "missing seal exits 1" "$code" "1"
contains "missing seal" "$err" "verify names missing seal"
printf 'bad line\n' > .ai/plans/p/SEAL.sha256
run plan verify .ai/plans/p
check "malformed seal exits 1" "$code" "1"
contains "SEAL-MALFORMED" "$out" "verify names malformed seal"

mkissue() { mkdir -p ".ai/plans/$1"; printf -- '---\nissue: %s\nstage: plan\n---\n' "$2" > ".ai/plans/$1/00-index.md"; echo keep > ".ai/plans/$1/note.txt"; }
repo; mkdir -p .ai/plans/archive
mkissue 2026-01-01-000000-old 191; mkissue keep 191; mkissue other 5; mkissue archive/already 191
run plan archive --issue 191 --keep .ai/plans/keep
check "archive exits 0" "$code" "0"
contains "moved" "$out" "archive prints the move"
[ -d .ai/plans/archive/2026-01-01-000000-old ] && ok "old plan moved" || bad "old plan moved"
[ -d .ai/plans/keep ] && ok "keep plan stays" || bad "keep plan stays"
[ -d .ai/plans/other ] && ok "other issue stays" || bad "other issue stays"
check "archived content unchanged" "$(cat .ai/plans/archive/2026-01-01-000000-old/note.txt)" "keep"
mkissue dry 191
run plan archive --issue 191 --keep .ai/plans/keep --dry-run
contains "would move" "$out" "dry run names the move"
[ -d .ai/plans/dry ] && ok "dry run moves nothing" || bad "dry run moves nothing"
repo; mkdir -p .ai/plans/archive/a .ai/plans/archive/b
mkissue a 191; mkissue b 191; mkissue c 191
run plan archive --issue 191 --keep .ai/plans/keep
check "collision exits 1" "$code" "1"
contains "archive/a" "$err" "collision names first target"; contains "archive/b" "$err" "collision names second target"
[ -d .ai/plans/a ] && [ -d .ai/plans/b ] && [ -d .ai/plans/c ] && ok "collisions move nothing" || bad "collisions move nothing"
repo; mkdir -p .ai/plans/2026-01-01-000000-demo
run plan progress --plan .ai/plans/2026-01-01-000000-demo --init --isolation "new branch feat/demo in place"
ledger="$(pwd -P)/.ai/sdd/2026-01-01-000000-demo/progress.md"
check "init exits 0" "$code" "0"; check "init prints ledger path" "$out" "$ledger"
contains "Isolation: new branch feat/demo in place" "$(cat "$ledger")" "init writes isolation"
run plan progress --plan .ai/plans/2026-01-01-000000-demo --task 1 --status complete --note "done"
check "task mode prints ledger path" "$out" "$ledger"
contains "Task 1: complete — done" "$(cat "$ledger")" "task complete line"
run plan progress --plan .ai/plans/2026-01-01-000000-demo --task 2 --status blocked --note "waiting"
contains "Task 2: blocked — waiting" "$(cat "$ledger")" "task blocked line"
out=$(printf 'report body\n' | "$art" plan progress --plan .ai/plans/2026-01-01-000000-demo --report --task 1 2>"$tmp/err"); code=$?
check "report exits 0" "$code" "0"
check "report mode prints ledger path" "$out" "$ledger"
contains "Task 1 report:" "$(cat "$ledger")" "report marker written"
contains "report body" "$(cat "$ledger")" "report body written"
mkdir -p .ai/plans/2026-01-01-000001-claim
run plan progress --plan .ai/plans/2026-01-01-000001-claim --init --isolation "in place" --claim-issue 191 --artefact .ai/plans/2026-01-01-000001-claim/00-index.md
ledger2="$(pwd -P)/.ai/sdd/2026-01-01-000001-claim/progress.md"
contains "Claim: #191 at agent:build, artefact: .ai/plans/2026-01-01-000001-claim/00-index.md" "$(cat "$ledger2")" "init writes claim line"
mkdir -p .ai/plans/2026-01-01-000002-refresh
run plan progress --plan .ai/plans/2026-01-01-000002-refresh --init --isolation "old isolation"
check "refresh setup exits 0" "$code" "0"
ledger3="$(pwd -P)/.ai/sdd/2026-01-01-000002-refresh/progress.md"
check "refresh setup line 2" "$(sed -n '2p' "$ledger3")" "Isolation: old isolation"
printf 'Execution: Inline Execution\n' >> "$ledger3"
run plan progress --plan .ai/plans/2026-01-01-000002-refresh --init --isolation "new branch feat/demo in place" --claim-issue 191 --artefact .ai/plans/2026-01-01-000002-refresh/00-index.md
check "re-init exits 0" "$code" "0"
check "re-init refreshes isolation line 2" "$(sed -n '2p' "$ledger3")" "Isolation: new branch feat/demo in place"
check "re-init inserts claim line 3" "$(sed -n '3p' "$ledger3")" "Claim: #191 at agent:build, artefact: .ai/plans/2026-01-01-000002-refresh/00-index.md"
check "claim ahead of execution line" "$(sed -n '4p' "$ledger3")" "Execution: Inline Execution"
run plan progress --plan .ai/plans/2026-01-01-000002-refresh --init --isolation "newer isolation" --claim-issue 999 --artefact .ai/plans/other/00-index.md
check "second re-init exits 0" "$code" "0"
check "second re-init refreshes isolation" "$(sed -n '2p' "$ledger3")" "Isolation: newer isolation"
check "existing claim line untouched" "$(sed -n '3p' "$ledger3")" "Claim: #191 at agent:build, artefact: .ai/plans/2026-01-01-000002-refresh/00-index.md"
mkdir -p .ai/plans/2026-01-01-000003-niso
ledger4="$(pwd -P)/.ai/sdd/2026-01-01-000003-niso/progress.md"
mkdir -p "$(dirname "$ledger4")"
printf '# SDD ledger — plan: %s\nExecution: Inline Execution\n' "$(pwd -P)/.ai/plans/2026-01-01-000003-niso" > "$ledger4"
run plan progress --plan .ai/plans/2026-01-01-000003-niso --init --isolation "in place" --claim-issue 42 --artefact .ai/plans/2026-01-01-000003-niso/00-index.md
check "missing-isolation init exits 0" "$code" "0"
check "missing isolation inserted line 2" "$(sed -n '2p' "$ledger4")" "Isolation: in place"
check "missing-isolation claim line 3" "$(sed -n '3p' "$ledger4")" "Claim: #42 at agent:build, artefact: .ai/plans/2026-01-01-000003-niso/00-index.md"
check "missing-isolation execution line 4" "$(sed -n '4p' "$ledger4")" "Execution: Inline Execution"
printf '# SDD ledger — plan: /other/plan\n' > "$ledger"
run plan progress --plan .ai/plans/2026-01-01-000000-demo --task 3 --status complete
check "mismatched ledger exits 1" "$code" "1"; contains "another plan" "$err" "mismatch names the other plan"
repo; mkdir -p .ai/plans/inside; printf 'sdd = .ai/plans/inside\n' > .ai-paths
run plan progress --plan .ai/plans/inside --init --isolation x
check "scratch inside plan exits 1" "$code" "1"; contains "inside the plan directory" "$err" "inside-plan refusal"

repo; git config user.email t@example.com; git config user.name t
git commit --allow-empty -q -m init
echo a > tracked.txt; git add tracked.txt; git commit -q -m add
run proof run -- printf hello
check "proof run exits 0" "$code" "0"
contains "Verified:" "$out" "proof prints Verified header"
contains "- Command: printf hello" "$out" "proof prints the command"
contains "- Exit: 0" "$out" "proof prints the exit status"
contains "- Tree:" "$out" "proof prints the tree fingerprint"
receipt="$(pwd -P)/.ai/sdd/_proof/proof.json"
contains "$receipt" "$out" "proof prints the output path"
python3 - "$receipt" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
assert r["command"] == "printf hello"
assert r["exit_code"] == 0 and r["status"] == "passed"
assert len(r["fingerprint"]) == 64 and "hello" in r["output"]
assert r["output_tail"][-1] == "hello"
PY
check "receipt fields hold" "$?" "0"
run proof require
check "proof require exits 0" "$code" "0"
contains "proof ok" "$out" "proof require prints ok"
echo b > tracked.txt
run proof require
check "tracked edit makes receipt stale" "$code" "1"
contains "stale" "$err" "stale reason"; contains "artefact proof run -- printf hello" "$err" "rerun form"
git checkout -- tracked.txt
echo u > untracked.txt
run proof require
check "untracked file makes receipt stale" "$code" "1"
contains "stale" "$err" "untracked file names stale"
rm untracked.txt
run proof run -- false
check "failed command exits 1" "$code" "1"
contains "- Exit: 1" "$out" "failed proof prints exit 1"
run proof require
check "failed receipt exits 1" "$code" "1"
contains "failed" "$err" "require names failed command"
contains "artefact proof run -- false" "$err" "failed rerun names command"
mkdir -p .ai/plans/p
run proof run --plan .ai/plans/p -- true
check "plan proof exits 0" "$code" "0"
[ -f .ai/sdd/p/proof.json ] && ok "plan receipt in scratch" || bad "plan receipt in scratch"
run proof require --plan .ai/plans/p
check "plan require exits 0" "$code" "0"
rm -f .ai/sdd/_proof/proof.json
run proof require
check "missing receipt exits 1" "$code" "1"
contains "missing" "$err" "missing receipt reason"; contains "artefact proof run" "$err" "missing rerun form"

repo; git config user.email t@example.com; git config user.name t; git commit --allow-empty -q -m init
echo a > tracked.txt; git add tracked.txt; git commit -q -m add
mkdir -p .ai/specs
cat > .ai/specs/s.md <<'MD'
---
topic: demo
status: ready
gate: passed
repo: o/r
issue: 0
revision: 1
base: abc1234
touches: []
---
## Success Criteria
- SC-1: first claim. Proof: `true`
- SC-2: same command claim. Proof: `true`
- SC-3: manual claim. Proof: manual — checked by eye. Recorded: the issue.
- SC-4: failing claim. Proof: `false`
MD
run proof run --spec .ai/specs/s.md
check "criteria run with a failure exits 1" "$code" "1"
contains "SC-1, SC-2" "$out" "run prints grouped ids"
contains "SC-3" "$out" "run prints manual id"
contains "not machine-proven" "$out" "run marks manual id"
crit="$(pwd -P)/.ai/sdd/_proof/criteria.json"
[ -f "$crit" ] && ok "criteria receipt written" || bad "criteria receipt written"
python3 - "$crit" <<'PY'
import json, sys
r = json.load(open(sys.argv[1]))
by_cmd = {c["command"]: c for c in r["criteria"]}
assert by_cmd["true"]["ids"] == ["SC-1", "SC-2"], by_cmd
assert by_cmd["false"]["ids"] == ["SC-4"]
assert by_cmd["false"]["exit_code"] == 1 and by_cmd["false"]["status"] == "failed"
assert r["manual"] == ["SC-3"]
assert len(r["fingerprint"]) == 64
assert "output_tail" in by_cmd["true"]
PY
check "criteria receipt groups identical commands" "$?" "0"
sed -i 's|- SC-4: failing claim. Proof: `false`|- SC-4: passing claim. Proof: `true`|' .ai/specs/s.md
run proof run --spec .ai/specs/s.md
check "passing criteria run exits 0" "$code" "0"
run proof run --spec .ai/specs/gone.md
check "missing spec run exits 1" "$code" "1"
contains "spec file not found" "$err" "missing spec names the file"

repo; git config user.email t@example.com; git config user.name t; git commit --allow-empty -q -m init
echo a > tracked.txt; git add tracked.txt; git commit -q -m add
mkdir -p .ai/specs
cat > .ai/specs/s.md <<'MD'
---
topic: demo
status: ready
gate: passed
repo: o/r
issue: 0
revision: 1
base: abc1234
touches: []
---
## Success Criteria
- SC-1: first claim. Proof: `true`
- SC-3: manual claim. Proof: manual — checked by eye. Recorded: the issue.
- SC-4: failing claim. Proof: `false`
MD
run proof run -- true
run proof run --spec .ai/specs/s.md
run proof require
check "suite-only require not staled by criteria receipt" "$code" "0"
run proof require --spec .ai/specs/s.md
check "failed criteria require exits 1" "$code" "1"
contains "failed" "$err" "require names failed criterion"
contains "artefact proof run --spec .ai/specs/s.md" "$err" "require names criteria rerun"
sed -i 's|Proof: `false`|Proof: `true`|' .ai/specs/s.md
run proof run -- true
run proof require --spec .ai/specs/s.md
check "edited command require exits 1" "$code" "1"
contains "mismatched" "$err" "require names mismatched command"
sed -i 's|- SC-4: failing claim. Proof: `true`|- SC-4: passing claim. Proof: `true`|' .ai/specs/s.md
run proof run --spec .ai/specs/s.md
run proof run -- true
run proof require --spec .ai/specs/s.md
check "passing criteria require exits 0" "$code" "0"
contains "SC-3" "$out" "require lists manual criterion"
contains "not machine-proven" "$out" "require marks manual criterion"
echo b > tracked.txt
run proof run -- true
run proof require --spec .ai/specs/s.md
check "edited tree require exits 1" "$code" "1"
contains "stale" "$err" "require names stale receipt"
contains "criteria receipt stale" "$err" "require names criteria stale receipt"
git checkout -- tracked.txt
run proof run -- true
rm -f .ai/sdd/_proof/criteria.json
run proof require --spec .ai/specs/s.md
check "missing criteria require exits 1" "$code" "1"
contains "missing" "$err" "require names missing criteria receipt"

repo; git config user.email t@example.com; git config user.name t; git commit --allow-empty -q -m init
printf '.ai/\n' > .gitignore
echo a > tracked.txt; git add .gitignore tracked.txt; git commit -q -m add
mkdir -p .ai/specs
cat > .ai/specs/s.md <<'MD'
---
topic: demo
status: ready
gate: passed
repo: o/r
issue: 0
revision: 1
base: abc1234
touches: []
---
## Success Criteria
- SC-1: first claim. Proof: `true`
- SC-3: manual claim. Proof: manual — checked by eye. Recorded: the issue.
MD
run proof run -- true
run proof run --spec .ai/specs/s.md
check "gitignored spec baseline run exits 0" "$code" "0"
run proof require --spec .ai/specs/s.md
check "gitignored spec baseline require exits 0" "$code" "0"
sed -i 's|- SC-1: first claim. Proof: `true`|- SC-1: first claim. Proof: manual — checked by eye. Recorded: the issue.|' .ai/specs/s.md
run proof require --spec .ai/specs/s.md
check "code criterion flipped to manual require exits 1" "$code" "1"
contains "mismatched" "$err" "flipped criterion names mismatched"
contains "SC-1" "$err" "flipped criterion names SC-1"
contains "artefact proof run --spec .ai/specs/s.md" "$err" "flipped criterion names criteria rerun"
sed -i '/^- SC-/d' .ai/specs/s.md
run proof require --spec .ai/specs/s.md
check "zero criteria require exits 1" "$code" "1"
contains "missing" "$err" "zero criteria names missing"
contains "artefact proof run --spec .ai/specs/s.md" "$err" "zero criteria names criteria rerun"
cat > .ai/specs/s.md <<'MD'
---
topic: demo
status: ready
gate: passed
repo: o/r
issue: 0
revision: 1
base: abc1234
touches: []
---
## Success Criteria
- SC-3: manual claim. Proof: manual — checked by eye. Recorded: the issue.
MD
run proof run --spec .ai/specs/s.md
check "manual-only criteria run exits 0" "$code" "0"
run proof require --spec .ai/specs/s.md
check "manual-only criteria require exits 0" "$code" "0"
contains "SC-3" "$out" "manual-only require lists manual criterion"
contains "not machine-proven" "$out" "manual-only require marks manual criterion"

repo; git config user.email t@example.com; git config user.name t; git commit --allow-empty -q -m init
export PATH="$here/../bin:$PATH"
run hooks install
check "hooks install exits 0" "$code" "0"
hd="$(git rev-parse --git-path hooks)"; case "$hd" in /*) ;; *) hd="$(pwd -P)/$hd" ;; esac
for h in commit-msg pre-commit; do
  [ -x "$hd/$h" ] && ok "$h is executable" || bad "$h is executable"
  contains "# managed by artefact" "$(head -3 "$hd/$h")" "$h has managed marker"
done
repo; mkdir -p .git/hooks
printf '#!/bin/sh\necho foreign\n' > .git/hooks/commit-msg; chmod +x .git/hooks/commit-msg
run hooks install
check "unmanaged hook exits 1" "$code" "1"
contains "not managed" "$err" "unmanaged hook names condition"; contains "--force" "$err" "unmanaged hook names fix"
check "unmanaged hook left alone" "$(cat .git/hooks/commit-msg)" "#!/bin/sh
echo foreign"
[ ! -e .git/hooks/pre-commit ] && ok "pre-commit not written on refusal" || bad "pre-commit not written on refusal"
run hooks install --force
check "force replaces hook" "$code" "0"; contains "# managed by artefact" "$(head -3 .git/hooks/commit-msg)" "forced hook has marker"
repo; run hooks install
hd="$(git rev-parse --git-path hooks)"; case "$hd" in /*) ;; *) hd="$(pwd -P)/$hd" ;; esac
msg="$tmp/msg"
printf '%051d\n' 0 > "$msg"
out=$("$hd/commit-msg" "$msg" 2>&1); code=$?; check "long title exits 1" "$code" "1"; contains "50" "$out" "long title names limit"
printf 'Title.\n' > "$msg"
out=$("$hd/commit-msg" "$msg" 2>&1); code=$?; check "period title exits 1" "$code" "1"; contains "trailing period" "$out" "period refusal"
python3 - "$msg" <<'PY'
import sys
open(sys.argv[1], "w").write("Good title\n" + "b" * 73 + "\n")
PY
out=$("$hd/commit-msg" "$msg" 2>&1); code=$?; check "long body exits 1" "$code" "1"; contains "72" "$out" "long body names limit"
python3 - "$msg" <<'PY'
import sys
open(sys.argv[1], "w").write("Good title\nhttps://example.com/" + "b" * 80 + "\n")
PY
out=$("$hd/commit-msg" "$msg" 2>&1); code=$?; check "URL body line passes" "$code" "0"
repo; mkplan; run hooks install
hd="$(git rev-parse --git-path hooks)"; case "$hd" in /*) ;; *) hd="$(pwd -P)/$hd" ;; esac
run plan seal .ai/plans/p; git add .ai/plans/p
out=$("$hd/pre-commit" 2>&1); code=$?; check "sealed plan passes pre-commit" "$code" "0"
echo '# changed' >> .ai/plans/p/01-one.md; git add .ai/plans/p/01-one.md
out=$("$hd/pre-commit" 2>&1); code=$?; check "changed sealed plan fails pre-commit" "$code" "1"
contains "artefact plan seal .ai/plans/p" "$out" "pre-commit prints re-seal command"
run plan seal .ai/plans/p
out=$("$hd/pre-commit" 2>&1); code=$?; check "re-sealed plan passes pre-commit" "$code" "0"

# specs path + spec check
mkspec() { local h; rm -rf .ai/specs; mkdir -p .ai/specs
  { printf -- '---\ntopic: demo\nstatus: ready\ngate: passed\nrepo: example/repo\nissue: 0\nrevision: 1\nbase: 1234567890abcdef1234567890abcdef12345678\ntouches: []\n---\n'
    for h in Intent 'Problem Statement' Solution 'User Stories' 'Success Criteria' 'Implementation Decisions' Seams 'Testing Decisions' 'Out of Scope' 'Further Notes' Revisions; do
      if [ "$h" = Intent ]; then printf '\n## %s\n\nnone\n' "$h";
      else printf '\n## %s\n\nbody\n' "$h"; fi
    done; } > .ai/specs/demo.md
    python3 - <<'PY'
from pathlib import Path
p = Path(".ai/specs/demo.md")
lines = p.read_text().splitlines()
out = []
for line in lines:
    out.append(line)
    if line.strip() == "## Success Criteria":
        out.append("- SC-1: demo claim. Proof: `true`")
    if line.strip() == "## User Stories":
        out.append("- US-1: demo story")
    if line.strip() == "## Implementation Decisions":
        out.append("- DEC-1: demo decision")
    if line.strip() == "## Seams":
        out.append("- SM-1: demo seam")
    if line.strip() == "## Testing Decisions":
        out.append("- TD-1: demo testing decision")
    if line.strip() == "## Out of Scope":
        out.append("- OOS-1: demo boundary")
p.write_text("\n".join(out) + "\n")
PY
}
repo; mkspec
out=$(PYTHONPATH="$here/.." python3 -c 'from artefact import paths; print(paths.specs_dir())')
check "specs dir defaults to .ai/specs" "$out" "$(pwd -P)/.ai/specs"
printf 'specs = notes/specs\n' > .ai-paths
out=$(PYTHONPATH="$here/.." python3 -c 'from artefact import paths; print(paths.specs_dir())')
check "specs dir reads .ai-paths" "$out" "$(pwd -P)/notes/specs"
repo; mkspec
run spec check .ai/specs/demo.md
check "valid spec exits 0" "$code" "0"
check "valid spec prints nothing" "$out" ""
for f in topic status gate repo issue revision base touches; do
  repo; mkspec
  grep -v "^$f:" .ai/specs/demo.md > "$tmp/spec.md"; cp "$tmp/spec.md" .ai/specs/demo.md
  run spec check .ai/specs/demo.md
  check "missing $f exits 1" "$code" "1"
  contains "FIELD-MISSING" "$out" "missing $f names FIELD-MISSING"
done
repo; mkspec; sed -i 's/^status: ready/status: bogus/' .ai/specs/demo.md
run spec check .ai/specs/demo.md
check "bad status exits 1" "$code" "1"
contains "FIELD-BAD" "$out" "bad status names FIELD-BAD"
repo; mkspec; sed -i 's/^gate: passed/gate: failed — x: y/' .ai/specs/demo.md
run spec check .ai/specs/demo.md
check "ready with failed gate exits 1" "$code" "1"
contains "GATE-PAIR" "$out" "ready with failed gate names GATE-PAIR"
repo; mkspec; sed -i -e 's/^status: ready/status: draft/' -e 's/^gate: passed/gate: failed — x: y/' .ai/specs/demo.md
run spec check .ai/specs/demo.md
check "failed gate without needs-triage exits 1" "$code" "1"
for h in Intent 'Problem Statement' Solution 'User Stories' 'Success Criteria' 'Implementation Decisions' Seams 'Testing Decisions' 'Out of Scope' 'Further Notes' Revisions; do
  repo; mkspec; sed -i "s/^## $h$/heading removed/" .ai/specs/demo.md
  run spec check .ai/specs/demo.md
  check "missing section $h exits 1" "$code" "1"
  contains "SECTION-MISSING" "$out" "missing $h names SECTION-MISSING"
done
for tok in TBD TODO FIXME '???'; do
  repo; mkspec; printf '\n%s\n' "$tok" >> .ai/specs/demo.md
  run spec check .ai/specs/demo.md
  check "placeholder $tok exits 1" "$code" "1"
  contains "PLACEHOLDER" "$out" "$tok names PLACEHOLDER"
done
repo; mkspec; printf '\n~~~text\nTBD\nTODO\nFIXME\n???\n~~~\n' >> .ai/specs/demo.md
run spec check .ai/specs/demo.md
check "placeholders inside a fence exit 0" "$code" "0"
repo; run spec check .ai/specs/demo.md
check "missing spec exits 2" "$code" "2"
repo; mkspec; cp .ai/specs/demo.md "$tmp/outside.md"
run spec check "$tmp/outside.md"
check "spec outside specs dir exits 1" "$code" "1"
contains "OUTSIDE-SPECS" "$out" "outside file names OUTSIDE-SPECS"
run spec check "$tmp/outside.md" --outside-reason "example design"
check "outside reason exits 0" "$code" "0"
repo; mkspec; sed -i 's/^status: ready/status: bogus/' .ai/specs/demo.md
before=$(sha256sum .ai/specs/demo.md | cut -d' ' -f1)
run spec check .ai/specs/demo.md
check "spec check does not edit the spec" "$(sha256sum .ai/specs/demo.md | cut -d' ' -f1)" "$before"
repo; mkspec
rewrite_oos() { python3 - "$1" <<'PY'
import sys
from pathlib import Path
p = Path(".ai/specs/demo.md")
lines = p.read_text().splitlines()
out = []
i = 0
while i < len(lines):
    out.append(lines[i])
    if lines[i].strip() == "## Out of Scope":
        i += 1
        while i < len(lines) and not lines[i].startswith("## "):
            i += 1
        if sys.argv[1]:
            out.append(sys.argv[1])
        continue
    i += 1
p.write_text("\n".join(out) + "\n")
PY
}
rewrite_oos ""
run spec check .ai/specs/demo.md
check "blank out of scope exits 1" "$code" "1"
contains "OUT-OF-SCOPE-EMPTY" "$out" "blank section names OUT-OF-SCOPE-EMPTY"
repo; mkspec; rewrite_oos "- "
run spec check .ai/specs/demo.md
check "empty bullet alone exits 1" "$code" "1"
contains "OUT-OF-SCOPE-EMPTY" "$out" "empty bullet names OUT-OF-SCOPE-EMPTY"
repo; mkspec; rewrite_oos "- OOS-1: Nothing is excluded."
run spec check .ai/specs/demo.md
check "nothing-excluded line exits 0" "$code" "0"
repo; mkspec; rewrite_oos "- OOS-1: some boundary"
run spec check .ai/specs/demo.md
check "untagged bullet exits 0" "$code" "0"
repo; mkspec; rewrite_oos "- OOS-1: never: some concept"
run spec check .ai/specs/demo.md
check "never bullet with no reason exits 1" "$code" "1"
contains "OUT-OF-SCOPE-TAG" "$out" "malformed never bullet names OUT-OF-SCOPE-TAG"
repo; mkspec; rewrite_oos "- OOS-1: later: some concept —"
run spec check .ai/specs/demo.md
check "later bullet with empty reason exits 1" "$code" "1"
contains "OUT-OF-SCOPE-TAG" "$out" "malformed later bullet names OUT-OF-SCOPE-TAG"
repo; mkspec; rewrite_oos "- OOS-1: never: some concept — some reason"
run spec check .ai/specs/demo.md
check "tagged bullet with reason exits 0" "$code" "0"
repo; mkspec; rewrite_oos "- Nothing is excluded."
run spec check .ai/specs/demo.md
check "old nothing excluded form exits 1" "$code" "1"
contains "OUT-OF-SCOPE-ID" "$out" "old nothing form names OUT-OF-SCOPE-ID"

repo; mkspec; rewrite_oos "- never: some concept — some reason"
run spec check .ai/specs/demo.md
check "old tagged form exits 1" "$code" "1"
contains "OUT-OF-SCOPE-ID" "$out" "old tagged form names OUT-OF-SCOPE-ID"

repo; mkspec; rewrite_oos "- OOS-1: never: some concept — some reason"$'\n'"- OOS-1: never: other concept — other reason"
run spec check .ai/specs/demo.md
check "duplicate OOS ID exits 1" "$code" "1"
contains "OUT-OF-SCOPE-DUP" "$out" "duplicate OOS names OUT-OF-SCOPE-DUP"

repo; mkspec; rewrite_oos "- OOS-1: later: some concept — some reason"
run spec check .ai/specs/demo.md
check "later bullet with ID exits 0" "$code" "0"
repo; mkspec; rewrite_oos "Nothing is excluded here."
run spec check .ai/specs/demo.md
check "prose only out of scope exits 1" "$code" "1"
contains "OUT-OF-SCOPE-EMPTY" "$out" "prose only section names OUT-OF-SCOPE-EMPTY"
repo; mkspec
rewrite_sc() { python3 - "$1" <<'PY'
import sys
from pathlib import Path
p = Path(".ai/specs/demo.md")
lines = p.read_text().splitlines()
out = []
i = 0
while i < len(lines):
    out.append(lines[i])
    if lines[i].strip() == "## Success Criteria":
        i += 1
        while i < len(lines) and not lines[i].startswith("## "):
            i += 1
        if sys.argv[1]:
            out.append(sys.argv[1])
        continue
    i += 1
p.write_text("\n".join(out) + "\n")
PY
}
rewrite_sc ""
run spec check .ai/specs/demo.md
check "blank success criteria exits 1" "$code" "1"
contains "SUCCESS-CRITERIA-EMPTY" "$out" "blank section names SUCCESS-CRITERIA-EMPTY"
repo; mkspec; rewrite_sc "- demo claim. Proof: \`true\`"
run spec check .ai/specs/demo.md
check "bullet with no SC ID exits 1" "$code" "1"
contains "SUCCESS-CRITERIA-ID" "$out" "no ID names SUCCESS-CRITERIA-ID"
repo; mkspec; rewrite_sc "- SC-1: demo claim."
run spec check .ai/specs/demo.md
check "bullet with no Proof exits 1" "$code" "1"
contains "SUCCESS-CRITERIA-PROOF" "$out" "no Proof names SUCCESS-CRITERIA-PROOF"
repo; mkspec; rewrite_sc "- SC-1: demo claim. Proof: true"
run spec check .ai/specs/demo.md
check "Proof with no backticks exits 1" "$code" "1"
contains "SUCCESS-CRITERIA-PROOF" "$out" "bare Proof names SUCCESS-CRITERIA-PROOF"
repo; mkspec; rewrite_sc $'- SC-1: demo claim. Proof: `true`\n- SC-1: second claim. Proof: `true`'
run spec check .ai/specs/demo.md
check "duplicate SC ID exits 1" "$code" "1"
contains "SUCCESS-CRITERIA-DUP" "$out" "duplicate names SUCCESS-CRITERIA-DUP"
repo; mkspec; rewrite_sc "- SC-1: demo claim. Proof: manual — checked by eye. Recorded: the issue."
run spec check .ai/specs/demo.md
check "manual Proof exits 0" "$code" "0"
repo; mkspec; rewrite_sc "- SC-1: demo claim. Proof: manual"
run spec check .ai/specs/demo.md
check "empty manual Proof exits 1" "$code" "1"
contains "SUCCESS-CRITERIA-PROOF" "$out" "empty manual names SUCCESS-CRITERIA-PROOF"
cat > /tmp/rewrite_section.py <<'PY'
import sys
from pathlib import Path
heading, body = sys.argv[1], sys.argv[2]
p = Path(".ai/specs/demo.md")
lines = p.read_text().splitlines()
out = []
i = 0
while i < len(lines):
    out.append(lines[i])
    if lines[i].strip() == f"## {heading}":
        i += 1
        while i < len(lines) and not lines[i].startswith("## "):
            i += 1
        if body:
            out.append(body)
        continue
    i += 1
p.write_text("\n".join(out) + "\n")
PY
rewrite_section() { python3 /tmp/rewrite_section.py "$1" "$2"; }

repo; mkspec
run spec check .ai/specs/demo.md
check "spec with unique item IDs exits 0" "$code" "0"

repo; mkspec; rewrite_section "User Stories" "- a story with no ID"
run spec check .ai/specs/demo.md
check "story bullet with no ID exits 1" "$code" "1"
contains "USER-STORIES-ID" "$out" "no US ID names USER-STORIES-ID"

repo; mkspec; rewrite_section "Implementation Decisions" "- DEC-1: one decision"$'\n'"- DEC-1: a second decision"
run spec check .ai/specs/demo.md
check "duplicate DEC ID exits 1" "$code" "1"
contains "IMPLEMENTATION-DECISIONS-DUP" "$out" "duplicate DEC names IMPLEMENTATION-DECISIONS-DUP"

repo; mkspec; rewrite_section "Seams" ""
run spec check .ai/specs/demo.md
check "seams section with no bullet exits 1" "$code" "1"
contains "SEAMS-EMPTY" "$out" "empty seams names SEAMS-EMPTY"

repo; mkspec; rewrite_section "Testing Decisions" "- a testing decision with no ID"$'\n'"- TD-2: a real one"
run spec check .ai/specs/demo.md
check "TD bullet with no ID exits 1" "$code" "1"
contains "TESTING-DECISIONS-ID" "$out" "no TD ID names TESTING-DECISIONS-ID"

repo; mkspec; rewrite_section "Implementation Decisions" "- a decision with no ID"
run spec check .ai/specs/demo.md
check "DEC bullet with no ID exits 1" "$code" "1"
contains "IMPLEMENTATION-DECISIONS-ID" "$out" "no DEC ID names IMPLEMENTATION-DECISIONS-ID"

repo; mkspec; rewrite_section "Seams" "- a seam with no ID"
run spec check .ai/specs/demo.md
check "SM bullet with no ID exits 1" "$code" "1"
contains "SEAMS-ID" "$out" "no SM ID names SEAMS-ID"

repo; mkspec; rewrite_section "User Stories" "- US-1: one story"$'\n'"- US-1: a second story"
run spec check .ai/specs/demo.md
check "duplicate US ID exits 1" "$code" "1"
contains "USER-STORIES-DUP" "$out" "duplicate US names USER-STORIES-DUP"

repo; mkspec; rewrite_section "Seams" "- SM-1: one seam"$'\n'"- SM-1: a second seam"
run spec check .ai/specs/demo.md
check "duplicate SM ID exits 1" "$code" "1"
contains "SEAMS-DUP" "$out" "duplicate SM names SEAMS-DUP"

repo; mkspec; rewrite_section "Testing Decisions" "- TD-1: one decision"$'\n'"- TD-1: a second decision"
run spec check .ai/specs/demo.md
check "duplicate TD ID exits 1" "$code" "1"
contains "TESTING-DECISIONS-DUP" "$out" "duplicate TD names TESTING-DECISIONS-DUP"

repo; mkspec; rewrite_section "User Stories" ""
run spec check .ai/specs/demo.md
check "US section with no bullet exits 1" "$code" "1"
contains "USER-STORIES-EMPTY" "$out" "empty US names USER-STORIES-EMPTY"

repo; mkspec; rewrite_section "Implementation Decisions" ""
run spec check .ai/specs/demo.md
check "DEC section with no bullet exits 1" "$code" "1"
contains "IMPLEMENTATION-DECISIONS-EMPTY" "$out" "empty DEC names IMPLEMENTATION-DECISIONS-EMPTY"

repo; mkspec; rewrite_section "Testing Decisions" ""
run spec check .ai/specs/demo.md
check "TD section with no bullet exits 1" "$code" "1"
contains "TESTING-DECISIONS-EMPTY" "$out" "empty TD names TESTING-DECISIONS-EMPTY"

repo; mkspec
run spec check .ai/specs/demo.md
check "no intent with none body exits 0" "$code" "0"
check "no intent with none body prints nothing" "$out" ""
repo; mkspec; sed -i 's/^none$/`intent\/demo.md` at revision 2/' .ai/specs/demo.md
run spec check .ai/specs/demo.md
check "body pointer with no frontmatter intent exits 1" "$code" "1"
contains "INTENT-MISMATCH" "$out" "pointer without frontmatter names INTENT-MISMATCH"
repo; mkspec; sed -i 's/^touches: \[\]$/touches: []\nintent: demo@2/' .ai/specs/demo.md
run spec check .ai/specs/demo.md
check "none body with frontmatter intent exits 1" "$code" "1"
contains "INTENT-MISMATCH" "$out" "none with frontmatter names INTENT-MISMATCH"
repo; mkspec; sed -i -e 's/^touches: \[\]$/touches: []\nintent: demo@2/' -e 's/^none$/`intent\/demo.md` at revision 1/' .ai/specs/demo.md
run spec check .ai/specs/demo.md
check "body revision differs from frontmatter exits 1" "$code" "1"
contains "INTENT-MISMATCH" "$out" "body revision mismatch names INTENT-MISMATCH"
repo; mkspec; sed -i -e 's/^touches: \[\]$/touches: []\nintent: demo@2/' -e 's/^none$/`intent\/other.md` at revision 2/' .ai/specs/demo.md
run spec check .ai/specs/demo.md
check "body slug differs from frontmatter exits 1" "$code" "1"
contains "INTENT-MISMATCH" "$out" "body slug mismatch names INTENT-MISMATCH"
repo; mkspec; sed -i 's/^touches: \[\]$/touches: []\nintent: demo/' .ai/specs/demo.md
run spec check .ai/specs/demo.md
check "malformed frontmatter intent exits 1" "$code" "1"
contains "INTENT-MISMATCH" "$out" "malformed frontmatter names INTENT-MISMATCH"
repo; mkspec; sed -i '/^## Intent$/,/^## Problem Statement$/s/^none$//' .ai/specs/demo.md
run spec check .ai/specs/demo.md
check "empty Intent section exits 1" "$code" "1"
contains "INTENT-MISMATCH" "$out" "empty Intent section names INTENT-MISMATCH"
mkintent() { mkdir -p .ai/intent; printf -- '---\nslug: demo\nrevision: %s\nupdated: 2026-01-01\nepic: 0\ntriage: %s\n---\n\n# Demo\n' "$1" "$2" > .ai/intent/demo.md; }
agreeing() { sed -i -e 's/^touches: \[\]$/touches: []\nintent: demo@2/' -e 's/^none$/`intent\/demo.md` at revision 2/' .ai/specs/demo.md; }
repo; mkspec; mkintent 2 done; agreeing
run spec check .ai/specs/demo.md
check "agreeing intent file exits 0" "$code" "0"
check "agreeing intent file prints nothing" "$out" ""
repo; mkspec; agreeing
run spec check .ai/specs/demo.md
check "missing intent file exits 1" "$code" "1"
contains "INTENT-FILE-MISSING" "$out" "missing intent file names INTENT-FILE-MISSING"
repo; mkspec; mkintent 1 done; agreeing
run spec check .ai/specs/demo.md
check "intent file revision differs exits 1" "$code" "1"
contains "INTENT-REVISION" "$out" "revision mismatch names INTENT-REVISION"
repo; mkspec; mkintent 2 open; agreeing
run spec check .ai/specs/demo.md
check "intent file triage open exits 1" "$code" "1"
contains "INTENT-TRIAGE-OPEN" "$out" "triage open names INTENT-TRIAGE-OPEN"

# spec drift
driftrepo() { repo
  git config user.email t@example.com; git config user.name t
  printf 'a\n' > a.txt; mkdir -p src; printf 'b\n' > src/b.txt
  git add .; git commit -q -m init
  mkdir -p .ai/specs
  { printf -- '---\ntopic: demo\nstatus: ready\ngate: passed\nrepo: r/r\nissue: 0\nrevision: 1\nbase: %s\ntouches:\n  - src/b.txt\n---\n' "$(git rev-parse HEAD)"
  } > .ai/specs/demo.md
}
driftrepo
run spec drift .ai/specs/demo.md
check "clean drift exits 0" "$code" "0"
contains "CLASS: clean" "$out" "clean class"
contains "ANCESTOR: yes" "$out" "ancestor yes"
driftrepo; printf 'c\n' >> src/b.txt; git add .; git commit -q -m change
run spec drift .ai/specs/demo.md
check "moved path exits 1" "$code" "1"
contains "CLASS: review" "$out" "review class"
contains "MOVED: src/b.txt" "$out" "moved path named"
before=$(sha256sum .ai/specs/demo.md | cut -d' ' -f1)
run spec drift .ai/specs/demo.md
check "spec drift does not edit the spec" "$(sha256sum .ai/specs/demo.md | cut -d' ' -f1)" "$before"
driftrepo; sed -i '/^base:/d' .ai/specs/demo.md
run spec drift .ai/specs/demo.md
check "no base exits 0" "$code" "0"
contains "CLASS: unverified" "$out" "unverified class"
driftrepo; sed -i -e 's/^touches:$/touches: []/' -e '/^  - src\/b.txt$/d' .ai/specs/demo.md
run spec drift .ai/specs/demo.md
check "empty touches exits 0" "$code" "0"
contains "MOVED: none" "$out" "empty touches reports none"
driftrepo; sed -i -e 's/^touches:$/touches: []/' -e '/^  - src\/b.txt$/d' .ai/specs/demo.md
printf 'c\n' >> src/b.txt; git add .; git commit -q -m change
run spec drift .ai/specs/demo.md
check "empty touches later commit exits 0" "$code" "0"
contains "MOVED: none" "$out" "empty touches later commit reports none"
contains "0 commits over none" "$out" "empty touches later commit zero commits"
driftrepo; git checkout -q --orphan fork; git commit -q -m orphan
run spec drift .ai/specs/demo.md
check "diverged base exits 1" "$code" "1"
contains "CLASS: semantic-stop" "$out" "semantic-stop class"
driftrepo; mkdir -p .ai/plans
{ printf -- '---\nspec: .ai/specs/demo.md@1\nbase: %s\n---\n' "$(git rev-parse HEAD)"; } > .ai/plans/index.md
run spec drift .ai/specs/demo.md --plan-index .ai/plans/index.md
check "matching plan index exits 0" "$code" "0"
{ printf -- '---\nspec: .ai/specs/demo.md@2\nbase: %s\n---\n' "$(git rev-parse HEAD)"; } > .ai/plans/index.md
run spec drift .ai/specs/demo.md --plan-index .ai/plans/index.md
check "plan revision mismatch exits 1" "$code" "1"
contains "CLASS: review" "$out" "revision mismatch reports review"
driftrepo; start=$(git branch --show-current)
git checkout -q -b landing-target
printf 'c\n' >> src/b.txt; git add src/b.txt; git commit -q -m target-move
git checkout -q "$start"
run spec drift .ai/specs/demo.md --target landing-target
check "target moved path exits 1" "$code" "1"
contains "CLASS: review" "$out" "target moved reports review"
contains "MOVED: src/b.txt" "$out" "target moved path named"
driftrepo; git branch target-clean
run spec drift .ai/specs/demo.md --target target-clean
check "target clean exits 0" "$code" "0"
contains "CLASS: clean" "$out" "target clean class"
driftrepo; git checkout -q --orphan landed; git commit -q -m orphan
run spec drift .ai/specs/demo.md --target landed
check "target diverged exits 1" "$code" "1"
contains "CLASS: semantic-stop" "$out" "target diverged reports semantic-stop"
driftrepo
run spec drift .ai/specs/demo.md --target no-such-ref
check "unknown target exits 0" "$code" "0"
contains "CLASS: unverified" "$out" "unknown target reports unverified"
contains "ANCESTOR: unknown" "$out" "unknown target ancestor unknown"

# review freeze
freerepo() { repo
  git config user.email t@example.com; git config user.name t
  printf 'a\n' > a.txt; git add a.txt; git commit -q -m one; base=$(git rev-parse HEAD)
  printf 'b\n' >> a.txt; git add a.txt; git commit -q -m two; head=$(git rev-parse HEAD)
}
freerepo
run review freeze --range "$base..$head"
check "freeze range exits 0" "$code" "0"
file=$(sed -n 's/^file: //p' <<<"$out")
check "printed hash matches payload" "$(sed -n 's/^hash: //p' <<<"$out")" "$(sha256sum "$file" | cut -d' ' -f1)"
contains "diff --git" "$(cat "$file")" "payload holds the diff"
contains "two" "$(cat "$file")" "payload holds the commit list"
freerepo
run review freeze --commit "$head"
check "freeze commit exits 0" "$code" "0"
contains "two" "$(cat "$(sed -n 's/^file: //p' <<<"$out")")" "commit payload holds the commit"
freerepo
run review freeze --files a.txt
check "freeze files exits 0" "$code" "0"
contains "a.txt" "$(cat "$(sed -n 's/^file: //p' <<<"$out")")" "file payload names the file"
freerepo
printf 'diff --git a/x b/x\n' > "$tmp/p.diff"
run review freeze --diff "$tmp/p.diff"
check "freeze pasted diff exits 0" "$code" "0"
contains "diff --git a/x b/x" "$(cat "$(sed -n 's/^file: //p' <<<"$out")")" "pasted diff is verbatim"
freerepo
run review freeze --range nope..nope
check "bad ref exits 2" "$code" "2"
run review freeze --diff "$tmp/missing.diff"
check "missing diff exits 2" "$code" "2"
freerepo; mkdir -p .ai/plans/p
run review freeze --range "$base..$head" --plan .ai/plans/p
file=$(sed -n 's/^file: //p' <<<"$out")
case "$file" in "$(pwd -P)"/.ai/sdd/p/*) ok "plan freeze writes to scratch" ;; *) bad "plan freeze writes to scratch" "$file" ;; esac
freerepo; printf 'dirty\n' >> a.txt
run review freeze --range "$base..$head"
check "dirty tree recorded exits 0" "$code" "0"
contains "dirty" "$out" "identity records dirty tree"

# root commit freeze
repo
git config user.email t@example.com; git config user.name t
printf 'a\n' > a.txt; git add a.txt; git commit -q -m root; rootsha=$(git rev-parse HEAD)
run review freeze --commit "$rootsha"
check "freeze root commit exits 0" "$code" "0"
file=$(sed -n 's/^file: //p' <<<"$out")
contains "diff --git" "$(cat "$file")" "root commit payload holds diff"
contains "root" "$(cat "$file")" "root commit payload holds subject"

# dev-tools/artefact/tests/test.sh
ledger() { cat > "$tmp/ledger.txt" <<'MD'
- Critical, src/a.ts:10, null deref on empty list
- Important, src/b.ts:20, missing error path
- Minor, src/c.ts:30, rename this variable
MD
}
repo; ledger
run review check-ledger "$tmp/ledger.txt"
check "clean ledger exits 0" "$code" "0"
contains "Critical" "$out" "counts Critical"
contains "Important" "$out" "counts Important"
printf -- '- blocking, src/a.ts:1, one\n- required, src/a.ts:2, two\n- important, src/a.ts:3, three\n- nit, src/a.ts:4, four\n- optional, src/a.ts:5, five\n- suggestion, src/a.ts:6, six\n' > "$tmp/foreign.txt"
run review check-ledger "$tmp/foreign.txt"
check "foreign severities exit 0" "$code" "0"
printf 'praise, src/a.ts:1, nice work\n' > "$tmp/bad.txt"
run review check-ledger "$tmp/bad.txt"
check "praise exits 1" "$code" "1"
printf 'learning, src/a.ts:1, learned something\n' > "$tmp/bad.txt"
run review check-ledger "$tmp/bad.txt"
check "learning exits 1" "$code" "1"
printf 'Critical, src/a.ts, no line number\n' > "$tmp/bad.txt"
run review check-ledger "$tmp/bad.txt"
check "missing location line exits 1" "$code" "1"
run review check-ledger --file "$tmp/bad.txt"
check "location line tolerated with --file" "$code" "0"
printf 'Critical, src/a.ts:1, TODO\n' > "$tmp/bad.txt"
run review check-ledger "$tmp/bad.txt"
check "placeholder remainder exits 1" "$code" "1"
printf 'Important, src/a.ts:1, missing check CWE-79\n' > "$tmp/cwe.txt"
run review check-ledger "$tmp/cwe.txt"
contains "CWE-79" "$out" "CWE id preserved"
run review check-ledger "$tmp/nope.txt"
check "missing ledger exits 2" "$code" "2"
ledger
run review settle "$tmp/ledger.txt" --finding 1 --disposition addressed --evidence "fixed in a1b2"
check "settle exits 0" "$code" "0"
check "settle appends one line" "$(wc -l < "$tmp/ledger.txt.settled.jsonl" | tr -d ' ')" "1"
python3 - "$tmp/ledger.txt.settled.jsonl" <<'PY'
import json, sys
row = json.loads(open(sys.argv[1]).read().splitlines()[0])
assert row["finding"] == 1 and row["disposition"] == "addressed"
assert row["evidence"] == "fixed in a1b2" and len(row["tree"]) == 40 and row["timestamp"]
PY
check "settle record fields hold" "$?" "0"
run review settle "$tmp/ledger.txt" --finding 9 --disposition addressed --evidence x
check "unknown finding exits 1" "$code" "1"
run review settle "$tmp/ledger.txt" --finding 2 --disposition addressed --evidence ""
check "empty evidence exits 1" "$code" "1"
run review settle "$tmp/ledger.txt" --finding 1 --disposition refuted --evidence "again"
check "second disposition exits 1" "$code" "1"
run review settle "$tmp/ledger.txt" --finding 1 --disposition refuted --evidence "again" --force
check "second disposition with --force exits 0" "$code" "0"
check "settle never edits the ledger" "$(wc -l < "$tmp/ledger.txt" | tr -d ' ')" "3"
run review status "$tmp/ledger.txt"
check "status exits 0" "$code" "0"
contains "addressed" "$out" "status shows the disposition"
contains "open" "$out" "status shows open findings"

repo
run --help
contains "format" "$out" "help names format"
run format --kind spec --target file
check "render spec file exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-render.md"
check "render starts with frontmatter" "$(head -n 1 "$tmp/fmt-render.md")" "---"
check "render topic is first field" "$(sed -n 2p "$tmp/fmt-render.md")" "topic: <topic>"
run format --kind spec --check "$tmp/fmt-render.md"
check "rendered spec passes check" "$code" "0"
run format --kind spec --target issue
check "render spec issue exits 0" "$code" "0"
contains "<!-- spec: <topic> -->" "$out" "issue render starts with marker"
check "spec issue Intent is first heading" "$(printf '%s\n' "$out" | grep '^## ' | head -n 1)" "## Intent"
contains '`intent/<slug>.md` at revision <N>' "$out" "spec issue Intent seed is the short pointer"
run format --kind spec --target file
check "spec file Intent is first heading" "$(printf '%s\n' "$out" | grep '^## ' | head -n 1)" "## Intent"
printf '%s\n' "$out" > "$tmp/fmt-render.md"
run format --kind nope --target file
check "unknown kind exits 2" "$code" "2"
contains "unknown kind" "$err" "unknown kind names the error"
run format --kind spec --target bogus
check "unknown target exits 2" "$code" "2"
contains "unknown target" "$err" "unknown target names the error"
contains "kind spec" "$err" "unknown target names the kind"
run format --kind spec --check "$tmp/no-such-file.md"
check "missing file exits 2" "$code" "2"
grep -v '^gate:' "$tmp/fmt-render.md" > "$tmp/fmt-drift.md"
run format --kind spec --check "$tmp/fmt-drift.md"
check "missing field exits 1" "$code" "1"
contains "FIELD-MISSING gate" "$out" "missing gate names FIELD-MISSING"
sed 's/^## Solution$/## SWAPH/; s/^## Problem Statement$/## Solution/; s/^## SWAPH$/## Problem Statement/' "$tmp/fmt-render.md" > "$tmp/fmt-swap.md"
run format --kind spec --check "$tmp/fmt-swap.md"
contains "SECTION-ORDER" "$out" "swap names SECTION-ORDER"
sed 's/| 1 | YYYY-MM-DD | <sha> | first gate |/| 0 | YYYY-MM-DD | <sha> | zeroth gate |\n| 1 | YYYY-MM-DD | <sha> | first gate |/' "$tmp/fmt-render.md" > "$tmp/fmt-table.md"
run format --kind spec --check "$tmp/fmt-table.md"
contains "TABLE-ORDER" "$out" "ascending rows name TABLE-ORDER"
# table scoping: a table in an earlier section must not hide the Revisions table
sed 's/^## Seams$/| A | B |\n| --- | --- |\n| 1 | x |\n\n## Seams/' "$tmp/fmt-render.md" > "$tmp/fmt-early.md"
run format --kind spec --check "$tmp/fmt-early.md"
check "earlier section table still passes check" "$code" "0"
check "earlier section table prints no findings" "$out" ""
sed 's/| 1 | YYYY-MM-DD | <sha> | first gate |/| 0 | YYYY-MM-DD | <sha> | zeroth gate |\n| 1 | YYYY-MM-DD | <sha> | first gate |/' "$tmp/fmt-early.md" > "$tmp/fmt-early-order.md"
run format --kind spec --check "$tmp/fmt-early-order.md"
check "ascending revisions rows exit 1" "$code" "1"
contains "TABLE-ORDER" "$out" "ascending revisions rows name TABLE-ORDER"

# dev-tools/artefact/tests/test.sh
repo
run format --kind spec --target file
printf '%s\n' "$out" > "$tmp/fmt-render.md"
sed 's/^## Solution$/## SWAPH/; s/^## Problem Statement$/## Solution/; s/^## SWAPH$/## Problem Statement/' "$tmp/fmt-render.md" > "$tmp/fmt-write.md"
run format --kind spec --write "$tmp/fmt-write.md"
check "write on swapped exits 0" "$code" "0"
cmp -s "$tmp/fmt-write.md" "$tmp/fmt-render.md"
check "write restores section order" "$?" "0"
awk 'NR==2{a=$0;next} NR==3{print; print a; next}1' "$tmp/fmt-render.md" > "$tmp/fmt-write.md"
run format --kind spec --write "$tmp/fmt-write.md"
check "write on field order exits 0" "$code" "0"
cmp -s "$tmp/fmt-write.md" "$tmp/fmt-render.md"
check "write restores field order" "$?" "0"
sed 's/| 1 | YYYY-MM-DD | <sha> | first gate |/| 0 | YYYY-MM-DD | <sha> | zeroth gate |\n| 1 | YYYY-MM-DD | <sha> | first gate |/' "$tmp/fmt-render.md" > "$tmp/fmt-write.md"
run format --kind spec --check "$tmp/fmt-write.md"
contains "TABLE-ORDER" "$out" "ascending rows name TABLE-ORDER"
run format --kind spec --write "$tmp/fmt-write.md"
check "write fixes table order" "$code" "0"
run format --kind spec --check "$tmp/fmt-write.md"
check "written table passes check" "$code" "0"
run format --kind intent --target file
printf '%s\n' "$out" > "$tmp/fmt-intent.md"
sed 's/| 1 | YYYY-MM-DD | intent created | — | all slices |/| 1 | YYYY-MM-DD | intent created | — | all slices |\n| 2 | YYYY-MM-DD | second | — | all slices |/' "$tmp/fmt-intent.md" > "$tmp/fmt-intent2.md"
run format --kind intent --check "$tmp/fmt-intent2.md"
contains "TABLE-ORDER" "$out" "ascending intent rows name TABLE-ORDER"
run format --kind pack-index --target file
printf '%s\n' "$out" > "$tmp/fmt-pack.md"
sed 's/| 1 | <decision> | <role> | <default> | <where> |/| 1 | <decision> | <role> | <default> | <where> |\n| 2 | second | role | default | where |/' "$tmp/fmt-pack.md" > "$tmp/fmt-pack2.md"
run format --kind pack-index --check "$tmp/fmt-pack2.md"
check "rising decisions rows pass check" "$code" "0"
run format --kind pack-index --write "$tmp/fmt-pack2.md"
check "write on rising decisions exits 0" "$code" "0"
run format --kind pack-index --check "$tmp/fmt-pack2.md"
check "written rising decisions pass check" "$code" "0"
first=$(awk -F'|' '/^\| [0-9]+ \|/{gsub(/ /,"",$2); print $2; exit}' "$tmp/fmt-pack2.md")
check "first decisions row after write is 1" "$first" "1"
sed 's/| 1 | <decision> | <role> | <default> | <where> |/| 2 | second | role | default | where |\n| 1 | <decision> | <role> | <default> | <where> |/' "$tmp/fmt-pack.md" > "$tmp/fmt-pack3.md"
run format --kind pack-index --check "$tmp/fmt-pack3.md"
contains "TABLE-ORDER" "$out" "descending decisions rows name TABLE-ORDER"
grep -v '^gate:' "$tmp/fmt-render.md" > "$tmp/fmt-drift.md"
cp "$tmp/fmt-drift.md" "$tmp/fmt-write.md"
run format --kind spec --write "$tmp/fmt-write.md"
check "write on missing field exits 1" "$code" "1"
cmp -s "$tmp/fmt-write.md" "$tmp/fmt-drift.md"
check "failed write leaves file unchanged" "$?" "0"
cp "$tmp/fmt-render.md" "$tmp/fmt-write.md"
printf '\n## Appendix\n\nextra\n' >> "$tmp/fmt-write.md"
cp "$tmp/fmt-write.md" "$tmp/fmt-drift.md"
run format --kind spec --write "$tmp/fmt-write.md"
check "write on unknown section exits 1" "$code" "1"
contains "SECTION-UNKNOWN" "$out" "unknown section names SECTION-UNKNOWN"
cmp -s "$tmp/fmt-write.md" "$tmp/fmt-drift.md"
check "unknown section write unchanged" "$?" "0"
run format --kind spec --check "$tmp/fmt-render.md" --write "$tmp/fmt-write.md"
check "both modes exit 2" "$code" "2"
run format --kind spec --write "$tmp/no-such-file.md"
check "write missing file exits 2" "$code" "2"
cp "$tmp/fmt-render.md" "$tmp/fmt-write.md"
run format --kind spec --write "$tmp/fmt-write.md"
check "write on clean exits 0" "$code" "0"
cmp -s "$tmp/fmt-write.md" "$tmp/fmt-render.md"
check "write on clean changes nothing" "$?" "0"

# content after a defined table survives --write
cp "$tmp/fmt-render.md" "$tmp/fmt-after.md"
printf '\nnote after table\n' >> "$tmp/fmt-after.md"
cp "$tmp/fmt-after.md" "$tmp/fmt-after-in.md"
run format --kind spec --write "$tmp/fmt-after-in.md"
check "write with trailing prose exits 0" "$code" "0"
cmp -s "$tmp/fmt-after-in.md" "$tmp/fmt-after.md"
check "content after table survives write" "$?" "0"

# duplicate section is fatal
cp "$tmp/fmt-render.md" "$tmp/fmt-dupsec.md"
printf '\n## Problem Statement\n\ndup\n' >> "$tmp/fmt-dupsec.md"
cp "$tmp/fmt-dupsec.md" "$tmp/fmt-dupsec-in.md"
run format --kind spec --write "$tmp/fmt-dupsec-in.md"
check "duplicate section write exits 1" "$code" "1"
contains "SECTION-DUPLICATE" "$out" "duplicate section names SECTION-DUPLICATE"
cmp -s "$tmp/fmt-dupsec-in.md" "$tmp/fmt-dupsec.md"
check "duplicate section write unchanged" "$?" "0"

# duplicate frontmatter key is fatal
cp "$tmp/fmt-render.md" "$tmp/fmt-dupkey.md"
sed 's/^topic: <topic>$/topic: <topic>\ntopic: dup/' "$tmp/fmt-render.md" > "$tmp/fmt-dupkey.md"
cp "$tmp/fmt-dupkey.md" "$tmp/fmt-dupkey-in.md"
run format --kind spec --write "$tmp/fmt-dupkey-in.md"
check "duplicate key write exits 1" "$code" "1"
contains "FIELD-DUPLICATE" "$out" "duplicate key names FIELD-DUPLICATE"
cmp -s "$tmp/fmt-dupkey-in.md" "$tmp/fmt-dupkey.md"
check "duplicate key write unchanged" "$?" "0"

# equal adjacent sort values pass
sed 's/| 1 | YYYY-MM-DD | <sha> | first gate |/| 1 | YYYY-MM-DD | <sha> | first gate |\n| 1 | YYYY-MM-DD | <sha> | second gate |/' "$tmp/fmt-render.md" > "$tmp/fmt-equal.md"
run format --kind spec --check "$tmp/fmt-equal.md"
check "equal sort values pass check" "$code" "0"
cp "$tmp/fmt-equal.md" "$tmp/fmt-equal-in.md"
run format --kind spec --write "$tmp/fmt-equal-in.md"
check "equal sort values write exits 0" "$code" "0"
cmp -s "$tmp/fmt-equal-in.md" "$tmp/fmt-equal.md"
check "equal sort values write unchanged" "$?" "0"

# no-headings kind via module API
out=$(PYTHONPATH="$here/.." python3 -c '
from artefact import format as f
defn = {"fields": [], "headings": [], "tables": {}, "seeds": {}, "preamble": ""}
text = "a\n\n\n\nb\n\n"
out = f.normalize(text, defn)
assert out == "a\n\nb\n", repr(out)
assert f.normalize(out, defn) == out
assert f.findings(out, defn) == []
print("ok")
'); code=$?
check "no-headings kind normalizes idempotently" "$code" "0"

# dev-tools/artefact/tests/test.sh
repo
run format --kind intent --target file
check "render intent exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-intent.md"
check "intent slug is first field" "$(sed -n 2p "$tmp/fmt-intent.md")" "slug: <slug>"
contains "| Rev | Date | What changed | Why | Affected |" "$out" "intent render has revisions columns"
contains "- [<name>](<url>): <one line>" "$out" "intent render has slices index shape"
run format --kind intent --check "$tmp/fmt-intent.md"
check "rendered intent passes check" "$code" "0"
sed 's/^# <Name>$/# Demo Intent/' "$tmp/fmt-intent.md" > "$tmp/fmt-convert.md"
run format --kind intent --target issue --from-file "$tmp/fmt-convert.md"
check "convert intent exits 0" "$code" "0"
check "convert first line is the intent heading" "$(printf '%s\n' "$out" | sed -n 1p)" "# Demo Intent"
case "$out" in
  *slug:*|*revision:*|*triage:*) bad "convert drops frontmatter lines" "frontmatter line in output" ;;
  *) ok "convert drops frontmatter lines" ;;
esac
contains "## What it is" "$out" "convert keeps the body"
sed '1,7d' "$tmp/fmt-convert.md" > "$tmp/fmt-convert-nofm.md"
run format --kind intent --target issue --from-file "$tmp/fmt-convert-nofm.md"
check "convert without frontmatter exits 1" "$code" "1"
contains "FRONTMATTER-MISSING" "$out" "convert without frontmatter names FRONTMATTER-MISSING"
case "$out" in
  *"## What it is"*) bad "convert refusal prints no body" "body heading in refusal output" ;;
  *) ok "convert refusal prints no body" ;;
esac
grep -v '^# Demo Intent$' "$tmp/fmt-convert.md" > "$tmp/fmt-convert-nohead.md"
run format --kind intent --target issue --from-file "$tmp/fmt-convert-nohead.md"
check "convert without heading exits 1" "$code" "1"
contains "BODY-HEADING-MISSING" "$out" "convert without heading names BODY-HEADING-MISSING"
sed 's/| 1 | YYYY-MM-DD | intent created | — | all slices |/| 1 | YYYY-MM-DD | intent created | — | all slices |\n| 2 | YYYY-MM-DD | second | — | all slices |/' "$tmp/fmt-convert.md" > "$tmp/fmt-convert-drift.md"
run format --kind intent --target issue --from-file "$tmp/fmt-convert-drift.md"
check "convert on format findings exits 1" "$code" "1"
contains "TABLE-ORDER" "$out" "convert on format findings prints TABLE-ORDER"
run format --kind intent --target file --from-file "$tmp/fmt-convert.md"
check "convert with file target exits 2" "$code" "2"
contains "--kind intent --target issue" "$err" "convert with file target names the required form"
run format --kind slice --target issue --from-file "$tmp/fmt-convert.md"
check "convert with slice kind exits 2" "$code" "2"
run format --kind intent --target issue --from-file "$tmp/no-convert.md"
check "convert missing file exits 2" "$code" "2"
run format --kind intent --target issue --from-file "$tmp/fmt-convert.md" --check "$tmp/fmt-convert.md"
check "convert with check exits 2" "$code" "2"
run format --kind intent --target issue --from-file "$tmp/fmt-convert.md" --body-only
check "convert with body-only exits 2" "$code" "2"
run format --kind intent --target issue --from-file "$tmp/fmt-convert.md" --write "$tmp/fmt-convert.md"
check "convert with write exits 2" "$code" "2"
run format --kind intent --target issue
check "render intent issue exits 0" "$code" "0"
contains "slug: <slug>" "$out" "render intent issue shows the file skeleton"
run format --kind intent --target issue --body-only
check "render intent issue body-only exits 0" "$code" "0"
case "$out" in
  *slug:*) bad "intent issue body-only has no frontmatter" "slug line in body-only render" ;;
  *) ok "intent issue body-only has no frontmatter" ;;
esac
run format --kind slice --target issue
check "render slice exits 0" "$code" "0"
contains '`intent/<slug>.md` at revision <N>' "$out" "slice render has short pointer seed"
case "$out" in
  *"serves **"*) bad "slice render drops the serves clause" "found serves clause" ;;
  *) ok "slice render drops the serves clause" ;;
esac
case "$out" in
  *"Do not reopen"*|*"may be stale"*|*"The intent is settled"*) bad "slice render drops the warning wording" "found warning wording" ;;
  *) ok "slice render drops the warning wording" ;;
esac
printf '%s\n' "$out" > "$tmp/fmt-slice.md"
run format --kind slice --check "$tmp/fmt-slice.md"
check "rendered slice passes check" "$code" "0"
run format --kind intent-epic --target issue
check "render epic exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-epic.md"
check "epic headings in order" "$(grep '^## ' "$tmp/fmt-epic.md" | tr '\n' ';')" "## Intent;## Epic;## Slices;## Revisions;"
contains '| Rev | Date | What changed | Why | Affected |' "$out" "epic render has intent revisions columns"
contains '`intent/<slug>.md` at revision <N>' "$out" "epic render has short pointer seed"
case "$out" in
  *"**Pick up next**"*) bad "epic render has no Pick up next block" "found Pick up next" ;;
  *) ok "epic render has no Pick up next block" ;;
esac
case "$out" in
  *"**Intent file**"*) bad "epic render has no bold preamble" "found bold preamble" ;;
  *) ok "epic render has no bold preamble" ;;
esac
run format --kind intent-epic --check "$tmp/fmt-epic.md"
check "rendered epic passes check" "$code" "0"
grep -v '^## Slices$' "$tmp/fmt-epic.md" > "$tmp/fmt-epic-drift.md"
run format --kind intent-epic --check "$tmp/fmt-epic-drift.md"
check "epic missing heading exits 1" "$code" "1"
contains "SECTION-MISSING" "$out" "epic drift names SECTION-MISSING"

# dev-tools/artefact/tests/test.sh
repo
run format --kind plan-index --target file
check "render plan index exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-index.md"
check "index issue is first field" "$(sed -n 2p "$tmp/fmt-index.md")" "issue: 0"
contains "## Global Constraints" "$out" "index render has constraints"
run format --kind plan-index --check "$tmp/fmt-index.md"
check "rendered index passes check" "$code" "0"
run format --kind plan-task --target file
check "render plan task exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-task.md"
run format --kind plan-task --check "$tmp/fmt-task.md"
check "rendered task passes check" "$code" "0"
run format --kind plan-issue --target issue
check "render plan issue exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-planissue.md"
run format --kind plan-issue --check "$tmp/fmt-planissue.md"
check "rendered plan issue passes check" "$code" "0"
grep -v '^## Tasks' "$tmp/fmt-index.md" > "$tmp/fmt-index-drift.md"
run format --kind plan-index --check "$tmp/fmt-index-drift.md"
check "index missing section exits 1" "$code" "1"
contains "SECTION-MISSING Tasks" "$out" "index drift names SECTION-MISSING"
grep -v 'Derived criteria' "$tmp/fmt-index.md" > "$tmp/fmt-index-noderived.md"
run format --kind plan-index --check "$tmp/fmt-index-noderived.md"
check "index missing derived criteria exits 1" "$code" "1"
contains "CONTAINS-MISSING" "$out" "index drift names CONTAINS-MISSING"
contains "**Derived criteria:**" "$out" "index drift names the line"

repo
run format --kind brainstorm --target file
check "render brainstorm exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-brain.md"
contains "## Revisions" "$(cat "$tmp/fmt-brain.md")" "brainstorm render has spec sections"
run format --kind inline --target file
check "render inline exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-inline.md"
run format --kind inline --check "$tmp/fmt-inline.md"
check "rendered inline passes check" "$code" "0"
run format --kind inbox --target file
check "render inbox exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-inbox.md"
contains "## Where seen" "$out" "inbox render has where seen"
run format --kind inbox --check "$tmp/fmt-inbox.md"
check "rendered inbox passes check" "$code" "0"
run format --kind inbox --target issue
check "render inbox issue exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-inboxissue.md"
run format --kind inbox --target issue --check "$tmp/fmt-inboxissue.md"
check "rendered inbox issue passes check" "$code" "0"
run format --kind scope --target issue
check "render scope exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-scope.md"
contains "## Triage Notes" "$out" "scope render has triage notes"
run format --kind scope --check "$tmp/fmt-scope.md"
check "rendered scope passes check" "$code" "0"
run format --kind gate --target issue
check "render gate exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-gate.md"
run format --kind gate --check "$tmp/fmt-gate.md"
check "rendered gate passes check" "$code" "0"
grep -v '^## Testing' "$tmp/fmt-inline.md" > "$tmp/fmt-inline-drift.md"
run format --kind inline --check "$tmp/fmt-inline-drift.md"
check "inline missing section exits 1" "$code" "1"
contains "SECTION-MISSING Testing" "$out" "inline drift names SECTION-MISSING"

# body-only render (fix round)
run format --kind inline --target file --body-only
check "body-only render inline exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-inline-body.md"
check "body-only first line is heading" "$(sed -n '1p' <<<"$out")" "# <the change, one line>"
body_fence=$(printf '%s\n' "$out" | grep -cx -- '---' || true)
check "body-only has no fence" "$body_fence" "0"
run format --kind inline --target file --body-only --check "$tmp/fmt-inline.md"
check "body-only with check exits 2" "$code" "2"
contains "error:" "$err" "body-only check prints error"

# inbox frontmatter order (fix round)
run format --kind inbox --target file
check "inbox render exits 0 (order)" "$code" "0"
check "inbox frontmatter line 2 status" "$(sed -n '2p' <<<"$out")" "status: local-only"
check "inbox frontmatter line 3 captured" "$(sed -n '3p' <<<"$out")" "captured: YYYY-MM-DD"
check "inbox frontmatter line 4 title" "$(sed -n '4p' <<<"$out")" "title: <name>"
check "inbox frontmatter line 5 kind" "$(sed -n '5p' <<<"$out")" "kind: task"

# dev-tools/artefact/tests/test.sh
repo
for k in retro-incident retro-cycle adr release-notes glossary; do
  run format --kind "$k" --target file
  check "render $k exits 0" "$code" "0"
  printf '%s\n' "$out" > "$tmp/fmt-$k.md"
  run format --kind "$k" --check "$tmp/fmt-$k.md"
  check "rendered $k passes check" "$code" "0"
done
contains "## Decision" "$(cat "$tmp/fmt-adr.md")" "adr render has decision section"
contains "| Term | Definition | Avoid |" "$(cat "$tmp/fmt-glossary.md")" "glossary render has term table"
contains "**Guardrail proposal**" "$(cat "$tmp/fmt-retro-incident.md")" "incident render has guardrail"
grep -v 'Guardrail proposal' "$tmp/fmt-retro-incident.md" > "$tmp/fmt-retro-drift.md"
run format --kind retro-incident --check "$tmp/fmt-retro-drift.md"
check "incident drift exits 1" "$code" "1"
contains "CONTAINS-MISSING" "$out" "incident drift names CONTAINS-MISSING"
sed 's/| Term | Definition | Avoid |/| Term | Definition | Never |/' "$tmp/fmt-glossary.md" > "$tmp/fmt-gloss-drift.md"
run format --kind glossary --check "$tmp/fmt-gloss-drift.md"
check "glossary header drift exits 1" "$code" "1"
grep -v '^## Decision' "$tmp/fmt-adr.md" > "$tmp/fmt-adr-drift.md"
run format --kind adr --check "$tmp/fmt-adr-drift.md"
contains "SECTION-MISSING Decision" "$out" "adr drift names SECTION-MISSING"

# dev-tools/artefact/tests/test.sh
repo
for k in pack-index evidence-summary study-doc; do
  run format --kind "$k" --target file
  check "render $k exits 0" "$code" "0"
  printf '%s\n' "$out" > "$tmp/fmt-$k.md"
  run format --kind "$k" --check "$tmp/fmt-$k.md"
  check "rendered $k passes check" "$code" "0"
done
run format --kind pr-body --target issue
check "render pr body exits 0" "$code" "0"
printf '%s\n' "$out" > "$tmp/fmt-pr.md"
run format --kind pr-body --check "$tmp/fmt-pr.md"
check "rendered pr body passes check" "$code" "0"
contains "| Role | Read | You decide | You build or accept | You must not decide |" "$(cat "$tmp/fmt-pack-index.md")" "pack render has role table"
grep -v '^## Merge' "$tmp/fmt-pr.md" > "$tmp/fmt-pr2.md"
run format --kind pr-body --check "$tmp/fmt-pr2.md"
check "pr body without merge passes" "$code" "0"
grep -v '^## Classes' "$tmp/fmt-study-doc.md" > "$tmp/fmt-study2.md"
run format --kind study-doc --check "$tmp/fmt-study2.md"
check "study without classes passes" "$code" "0"
grep -v '^## Decisions' "$tmp/fmt-pack-index.md" > "$tmp/fmt-pack-drift.md"
run format --kind pack-index --check "$tmp/fmt-pack-drift.md"
check "pack drift exits 1" "$code" "1"
contains "SECTION-MISSING Decisions" "$out" "pack drift names SECTION-MISSING"
contains "**Summary (30 seconds):**" "$(cat "$tmp/fmt-pack-index.md")" "pack render has summary label"
contains "**This pack is:**" "$(cat "$tmp/fmt-pack-index.md")" "pack render has this pack is label"
contains "**This pack is not:**" "$(cat "$tmp/fmt-pack-index.md")" "pack render has this pack is not label"
grep -vF '**This pack is:**' "$tmp/fmt-pack-index.md" > "$tmp/fmt-pack-nopackis.md"
run format --kind pack-index --check "$tmp/fmt-pack-nopackis.md"
check "pack without this pack is exits 1" "$code" "1"
contains "CONTAINS-MISSING" "$out" "pack without this pack is names CONTAINS-MISSING"
grep -v '^Run:' "$tmp/fmt-evidence-summary.md" > "$tmp/fmt-ev-drift.md"
run format --kind evidence-summary --check "$tmp/fmt-ev-drift.md"
check "evidence drift exits 1" "$code" "1"
contains "CONTAINS-MISSING" "$out" "evidence drift names CONTAINS-MISSING"

# negative findings (final-fix-wave)
repo
run format --kind spec --target file
printf '%s\n' "$out" > "$tmp/fmt-neg.md"
awk 'NR==2{a=$0;next} NR==3{print; print a; next}1' "$tmp/fmt-neg.md" > "$tmp/fmt-neg-fieldorder.md"
run format --kind spec --check "$tmp/fmt-neg-fieldorder.md"
check "field order exits 1" "$code" "1"
contains "FIELD-ORDER" "$out" "field order names FIELD-ORDER"

awk 'NR==2{print; print "bogus: x"; next}1' "$tmp/fmt-neg.md" > "$tmp/fmt-neg-fieldunknown.md"
run format --kind spec --check "$tmp/fmt-neg-fieldunknown.md"
check "field unknown exits 1" "$code" "1"
contains "FIELD-UNKNOWN" "$out" "field unknown names FIELD-UNKNOWN"

sed 's/| Rev | Date | Base | What changed |/| Rev | Date | Nope | What changed |/' "$tmp/fmt-neg.md" > "$tmp/fmt-neg-badheader.md"
run format --kind spec --check "$tmp/fmt-neg-badheader.md"
check "bad header exits 1" "$code" "1"
contains "TABLE-SHAPE" "$out" "bad header names TABLE-SHAPE"

sed '/^| --- | --- | --- | --- |$/d' "$tmp/fmt-neg.md" > "$tmp/fmt-neg-nosep.md"
run format --kind spec --check "$tmp/fmt-neg-nosep.md"
check "missing separator exits 1" "$code" "1"
contains "TABLE-SHAPE" "$out" "missing separator names TABLE-SHAPE"

sed '/^| 1 | YYYY-MM-DD | <sha> | first gate |$/d' "$tmp/fmt-neg.md" > "$tmp/fmt-neg-nodata.md"
run format --kind spec --check "$tmp/fmt-neg-nodata.md"
check "no data rows exits 1" "$code" "1"
contains "TABLE-SHAPE" "$out" "no data rows names TABLE-SHAPE"

sed 's/| 1 | YYYY-MM-DD | <sha> | first gate |/| x | YYYY-MM-DD | <sha> | first gate |/' "$tmp/fmt-neg.md" > "$tmp/fmt-neg-nonnumeric.md"
run format --kind spec --check "$tmp/fmt-neg-nonnumeric.md"
check "non-numeric sort cell exits 1" "$code" "1"
contains "TABLE-SHAPE" "$out" "non-numeric sort cell names TABLE-SHAPE"

sed 's/first gate/TBD/' "$tmp/fmt-neg.md" > "$tmp/fmt-neg-placeholder.md"
run format --kind spec --check "$tmp/fmt-neg-placeholder.md"
check "placeholder exits 1" "$code" "1"
contains "PLACEHOLDER" "$out" "placeholder names PLACEHOLDER"

# optional frontmatter fields (spec)
run format --kind spec --target file
printf '%s\n' "$out" > "$tmp/fmt-opt.md"
awk 'NR==1{print; print "intent: foo"; next}1' "$tmp/fmt-opt.md" > "$tmp/fmt-opt-before.md"
run format --kind spec --check "$tmp/fmt-opt-before.md"
check "optional before required exits 1" "$code" "1"
contains "FIELD-ORDER" "$out" "optional before required names FIELD-ORDER"
cp "$tmp/fmt-opt-before.md" "$tmp/fmt-opt-before-write.md"
run format --kind spec --write "$tmp/fmt-opt-before-write.md"
check "optional before required write exits 0" "$code" "0"
run format --kind spec --check "$tmp/fmt-opt-before-write.md"
check "optional moved passes check" "$code" "0"
contains "intent: foo" "$(cat "$tmp/fmt-opt-before-write.md")" "optional field preserved after write"
awk '/^touches:/{print; print "intent: foo"; next}1' "$tmp/fmt-opt.md" > "$tmp/fmt-opt-after.md"
run format --kind spec --check "$tmp/fmt-opt-after.md"
check "optional after required passes" "$code" "0"
run format --kind spec --write "$tmp/fmt-opt-after.md"
check "optional after required write stable" "$code" "0"
contains "intent: foo" "$(cat "$tmp/fmt-opt-after.md")" "optional field preserved when after required"
run format --kind plan-index --target file
printf '%s\n' "$out" > "$tmp/fmt-plan-opt.md"
awk '/^stage:/{print; print "intent: foo"; print "spec: x.md"; next}1' "$tmp/fmt-plan-opt.md" > "$tmp/fmt-plan-opt2.md"
run format --kind plan-index --check "$tmp/fmt-plan-opt2.md"
check "plan-index optional fields pass check" "$code" "0"
run format --kind plan-index --write "$tmp/fmt-plan-opt2.md"
check "plan-index optional fields write exits 0" "$code" "0"
contains "intent: foo" "$(cat "$tmp/fmt-plan-opt2.md")" "plan-index optional intent preserved"
contains "spec: x.md" "$(cat "$tmp/fmt-plan-opt2.md")" "plan-index optional spec preserved"

# fenced headings are ignored
run format --kind spec --target file
printf '%s\n' "$out" > "$tmp/fmt-fence.md"
awk 'f==0 && /^## Problem Statement/{print "```"; print "## Not A Real Section"; print "## Revisions"; print "```"; print ""; f=1}1' "$tmp/fmt-fence.md" > "$tmp/fmt-fence2.md"
run format --kind spec --check "$tmp/fmt-fence2.md"
check "fenced headings ignored by check" "$code" "0"
cp "$tmp/fmt-fence2.md" "$tmp/fmt-fence3.md"
run format --kind spec --write "$tmp/fmt-fence3.md"
check "fenced headings write exits 0" "$code" "0"
run format --kind spec --check "$tmp/fmt-fence3.md"
check "fenced headings still pass after write" "$code" "0"

# leading frontmatter comment preserved
run format --kind spec --target file
printf '%s\n' "$out" > "$tmp/fmt-comment.md"
awk 'NR==1{print; print "# keep this comment"; next}1' "$tmp/fmt-comment.md" > "$tmp/fmt-comment2.md"
run format --kind spec --check "$tmp/fmt-comment2.md"
check "leading frontmatter comment passes check" "$code" "0"
run format --kind spec --write "$tmp/fmt-comment2.md"
check "leading frontmatter comment write exits 0" "$code" "0"
grep -q "# keep this comment" "$tmp/fmt-comment2.md"
check "leading frontmatter comment preserved" "$?" "0"

# duplicate heading does not mis-offset table findings
run format --kind spec --target file
printf '%s\n' "$out" > "$tmp/fmt-dup.md"
cat >> "$tmp/fmt-dup.md" << 'MD'

## Revisions

| Rev | Date | Base | What changed |
| --- | --- | --- | --- |
| 1 | YYYY-MM-DD | <sha> | first gate |
MD
run format --kind spec --check "$tmp/fmt-dup.md"
check "duplicate heading exits 1" "$code" "1"
contains "SECTION-DUPLICATE" "$out" "duplicate heading names SECTION-DUPLICATE"
if printf '%s\n' "$out" | grep -q "TABLE-SHAPE"; then
  bad "duplicate heading no table mis-offset" "unexpected TABLE-SHAPE: $out"
else
  ok "duplicate heading no table mis-offset"
fi

# golden fixtures
repo
fixture_dir="$here/fixtures/format"
missing=$(PYTHONPATH="$here/.." python3 -c "
from artefact.format import KINDS
from pathlib import Path
d = Path('$fixture_dir')
missing = []
for k in sorted(KINDS):
    name = k.replace(':', '--') + '.md'
    if not (d / name).is_file():
        missing.append(name)
print('\n'.join(missing))
")
[ -z "$missing" ] && ok "every kind has a fixture" || bad "every kind has a fixture" "missing: $missing"

for f in "$fixture_dir"/*.md; do
  [ -f "$f" ] || continue
  base=$(basename "$f")
  if [[ "$base" == *--file.md ]]; then
    kind=${base%--file.md}
    target=file
  elif [[ "$base" == *--issue.md ]]; then
    kind=${base%--issue.md}
    target=issue
  else
    bad "fixture name parses" "unexpected name: $base"
    continue
  fi
  run format --kind "$kind" --target "$target"
  check "fixture render exits 0 $base" "$code" "0"
  printf '%s\n' "$out" > "$tmp/fmt-fixture-render.md"
  cmp -s "$tmp/fmt-fixture-render.md" "$f"
  check "fixture render matches $base" "$?" "0"

  run format --kind "$kind" --target "$target" --check "$f"
  check "fixture check passes $base" "$code" "0"

  PYTHONPATH="$here/.." python3 -c "
from artefact.format import KINDS
from pathlib import Path
kind='$kind'; target='$target'; src=Path('$f'); dst=Path('$tmp/fmt-fixture-drift.md')
defn = KINDS[f'{kind}:{target}']
text = src.read_text()
if defn.get('headings'):
    lines = text.splitlines(keepends=True)
    idxs = []
    fence = False
    for i, l in enumerate(lines):
        s = l.strip()
        if s.startswith(chr(96)*3) or s.startswith('~~~'):
            fence = not fence
            continue
        if fence:
            continue
        if l.startswith('## '):
            idxs.append(i)
    if len(idxs) < 2:
        raise SystemExit('need 2 headings')
    a, b = idxs[0], idxs[1]
    c = idxs[2] if len(idxs) > 2 else len(lines)
    new = lines[:a] + lines[b:c] + lines[a:b] + lines[c:]
    dst.write_text(''.join(new))
else:
    needle = defn.get('contains', [])[0]
    lines = text.splitlines(keepends=True)
    out = []
    removed = False
    for l in lines:
        if not removed and needle in l:
            removed = True
            continue
        out.append(l)
    dst.write_text(''.join(out))
" 2>"$tmp/fmt-fixture-drift.err" || { bad "fixture drift build $base" "$(cat "$tmp/fmt-fixture-drift.err")"; continue; }

  run format --kind "$kind" --target "$target" --check "$tmp/fmt-fixture-drift.md"
  check "fixture drift check exits 1 $base" "$code" "1"

  run format --kind "$kind" --target "$target" --write "$tmp/fmt-fixture-drift.md"
  if [ "$code" = "0" ]; then
    cmp -s "$tmp/fmt-fixture-drift.md" "$f"
    check "fixture drift write restores $base" "$?" "0"
    run format --kind "$kind" --target "$target" --write "$tmp/fmt-fixture-drift.md"
    check "fixture second write exits 0 $base" "$code" "0"
    cmp -s "$tmp/fmt-fixture-drift.md" "$f"
    check "fixture second write stable $base" "$?" "0"
  else
    check "fixture drift write refuses fatal $base" "$code" "1"
    cmp -s "$tmp/fmt-fixture-drift.md" "$f"
    [ "$?" -ne 0 ] && ok "fixture fatal drift left file changed only by drift build $base" || bad "fixture fatal drift left file changed only by drift build $base"
    cp "$f" "$tmp/fmt-fixture-clean.md"
    run format --kind "$kind" --target "$target" --write "$tmp/fmt-fixture-clean.md"
    check "fixture clean write exits 0 $base" "$code" "0"
    cmp -s "$tmp/fmt-fixture-clean.md" "$f"
    check "fixture clean write stable $base" "$?" "0"
  fi
done

echo "approved is an optional spec field"
repo
run format --kind spec --target file
printf '%s\n' "$out" > "$tmp/fmt-appr.md"
awk '/^touches:/{print; print "approved: chew-test"; next}1' "$tmp/fmt-appr.md" > "$tmp/fmt-appr-field.md"
run format --kind spec --check "$tmp/fmt-appr-field.md"
check "spec with approved passes check" "$code" "0"
check "no findings for approved" "$out" ""
awk '/^touches:/{print; print "approvedd: chew-test"; next}1' "$tmp/fmt-appr.md" > "$tmp/fmt-appr-bogus.md"
run format --kind spec --check "$tmp/fmt-appr-bogus.md"
check "unknown lookalike field exits 1" "$code" "1"
contains "FIELD-UNKNOWN approvedd" "$out" "unknown lookalike names FIELD-UNKNOWN"

# loop fields are optional frontmatter fields
repo
run format --kind spec --target file
printf '%s\n' "$out" > "$tmp/fmt-loop.md"
awk '/^touches:/{print; print "pack: invoice-rework@v1.0#WP-1.1.1"; print "work_package: WP-1.1.1"; next}1' "$tmp/fmt-loop.md" > "$tmp/fmt-loop-spec.md"
run format --kind spec --check "$tmp/fmt-loop-spec.md"
check "spec with pack fields passes check" "$code" "0"
run format --kind spec --write "$tmp/fmt-loop-spec.md"
check "spec with pack fields write exits 0" "$code" "0"
contains "pack: invoice-rework@v1.0#WP-1.1.1" "$(cat "$tmp/fmt-loop-spec.md")" "spec pack field survives write"
contains "work_package: WP-1.1.1" "$(cat "$tmp/fmt-loop-spec.md")" "spec work_package field survives write"
awk '/^touches:/{print; print "packs: invoice-rework@v1.0#WP-1.1.1"; next}1' "$tmp/fmt-loop.md" > "$tmp/fmt-loop-bogus.md"
run format --kind spec --check "$tmp/fmt-loop-bogus.md"
check "spec with packs lookalike exits 1" "$code" "1"
contains "FIELD-UNKNOWN packs" "$out" "spec packs lookalike names FIELD-UNKNOWN"
for retro_kind in retro-cycle retro-incident; do
  run format --kind "$retro_kind" --target file
  printf '%s\n' "$out" > "$tmp/fmt-loop-retro.md"
  awk '/^proposals:/{print; print "roadmap: payload"; print "release: REL-1"; print "pack_ref: invoice-rework@v1.0#WP-1.1.1"; next}1' "$tmp/fmt-loop-retro.md" > "$tmp/fmt-loop-retro-field.md"
  run format --kind "$retro_kind" --check "$tmp/fmt-loop-retro-field.md"
  check "$retro_kind with loop fields passes check" "$code" "0"
done
run format --kind release-notes --target file
printf '%s\n' "$out" > "$tmp/fmt-loop-rel.md"
{ printf '%s\n' "---" "roadmap: payload" "release: REL-1" "pack_ref: invoice-rework@v1.0#WP-1.1.1" "---"; cat "$tmp/fmt-loop-rel.md"; } > "$tmp/fmt-loop-rel-field.md"
run format --kind release-notes --check "$tmp/fmt-loop-rel-field.md"
check "release-notes with loop fields passes check" "$code" "0"
run format --kind release-notes --write "$tmp/fmt-loop-rel-field.md"
check "release-notes with loop fields write exits 0" "$code" "0"
contains "roadmap: payload" "$(cat "$tmp/fmt-loop-rel-field.md")" "release-notes roadmap survives write"
contains "release: REL-1" "$(cat "$tmp/fmt-loop-rel-field.md")" "release-notes release survives write"
contains "pack_ref: invoice-rework@v1.0#WP-1.1.1" "$(cat "$tmp/fmt-loop-rel-field.md")" "release-notes pack_ref survives write"
run format --kind release-notes --check "$tmp/fmt-loop-rel.md"
check "release-notes with no frontmatter passes check" "$code" "0"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
