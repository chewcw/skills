#!/usr/bin/env bash
# Proves the behaviour-contract checks in validate_skills.py can fail.
#
# Builds a throwaway repo holding a copy of the gate plus minimal fake
# writing-plans, subagent-driven-development, and executing-plans skills
# carrying every contract token. Each mutation removes one token (or adds a
# bare progress.md) and the gate must fail naming it. Nothing touches the
# real tree or the network.
#
#   bash scripts/test_validate_skills.sh
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
gate="$here/validate_skills.py"
tmp=$(mktemp -d); pristine=$(mktemp -d); trap 'rm -rf "$tmp" "$pristine"' EXIT
pass=0 fail=0
ok() { pass=$((pass + 1)); printf '  ok   %s\n' "$1"; }
bad() { fail=$((fail + 1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check() { [ "$2" = "$3" ] && ok "$1" || bad "$1" "expected [$3] got [$2]"; }
check_contains() {
  case "$2" in *"$3"*) ok "$1" ;; *) bad "$1" "output missing [$3]" ;; esac
}

mkdir -p "$tmp/scripts" \
  "$tmp/skills/plan/writing-plans" \
  "$tmp/skills/build/subagent-driven-development" \
  "$tmp/skills/build/executing-plans" \
  "$tmp/skills/build/git-worktrees" \
  "$tmp/skills/define/intent-to-scopes" \
  "$tmp/skills/intake/triage" \
  "$tmp/skills/intake/capture" \
  "$tmp/skills/review/code-review" \
  "$tmp/skills/review/code-review/references" \
  "$tmp/skills/ship/retrospective" \
  "$tmp/skills/define/spec-to-issue" \
  "$tmp/skills/define/spec-to-issue/references" \
  "$tmp/skills/ship/finish-branch" \
  "$tmp/skills/define/spec-from-issue" \
  "$tmp/skills/define/spec-from-issue/references" \
  "$tmp/skills/plan/architect" \
  "$tmp/skills/plan/arena"
# The fake executing-plans fixture carries no flat site, while the real
# INTERP_BASELINE freezes one. Drop that entry from every temp gate copy.
# After Task 5 deletes the entry upstream there is nothing to strip.
reset_gate() {
  cp "$gate" "$tmp/scripts/validate_skills.py"
  python3 - "$tmp/scripts/validate_skills.py" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); t = p.read_text()
for line in ('    "skills/build/executing-plans/SKILL.md": 1,\n',
             '    "skills/define/grill-to-spec/SKILL.md": 1,\n',
             '    "skills/intake/triage/SKILL.md": 12,\n',
             '    "skills/intake/capture/SKILL.md": 7,\n'):
    t = t.replace(line, '', 1)
p.write_text(t)
PY
}
reset_gate
mkdir -p "$tmp/dev-tools/ste-lint/ste_lint"
cp "$here/../dev-tools/ste-lint/ste_lint/__init__.py" "$tmp/dev-tools/ste-lint/ste_lint/__init__.py"
cp "$here/../dev-tools/ste-lint/ste_lint/cli.py" "$tmp/dev-tools/ste-lint/ste_lint/cli.py"
mkdir -p "$tmp/dev-tools/artefact/artefact"
cp "$here/../dev-tools/artefact/artefact/"*.py "$tmp/dev-tools/artefact/artefact/"

cat > "$tmp/skills/plan/writing-plans/SKILL.md" <<'MD'
---
name: writing-plans
description: writes plans
---

Status lives in `$(ai-path sdd --name <plan-name>)/progress.md`.
Record status there, never in this plan directory.
Never write execution state into the plan directory.
Plan commands: `artefact plan create`, `artefact plan check`, `artefact plan seal`, `artefact plan verify`, `artefact plan archive`.
Render with `artefact format --kind plan-index --target file` and `artefact format --kind plan-task --target file`.
Fallback sections in order: Global Constraints, Conventions, Tasks. Fields: issue, stage.
Fallback task blocks: **Depends on:**, **Files:**, **Interfaces:**, **Non-goals:**.
Root form: `cd "$(git rev-parse --show-toplevel)"`. Never an absolute checkout path.
MD

cat > "$tmp/skills/build/subagent-driven-development/SKILL.md" <<'MD'
---
name: subagent-driven-development
description: runs plans with subagents
---

## Claim first

    work-queue claim --stage agent:build --issue <n>

A named dispatch replaces only the part the user named.
Check the ledger at `<scratch-dir>/progress.md`.
Line 3: `Claim: #<n> at agent:build, artefact: <path>`.
Brief `task-N-brief.md` maps to `task-N-report.md` and `task-N-stream.md`.
Capturing stdout does not replace the report file or the stream file.
Smoke it with the same dispatch shape and a long first prompt.
Then run the plan facts step from `executing-plans`, before the first dispatch.
Without `executing-plans`, read the version yourself.
Run `git ls-remote --tags origin` before the first dispatch.
Record one ledger line for it.
Amend a mechanical mismatch in the task brief. Stop on a semantic one.
Use `artefact plan progress` for every ledger write. Run `artefact plan verify <plan-dir>` before Task 1.
Freeze the diff with `artefact review freeze` before dispatching the reviewer.
MD

cat > "$tmp/skills/build/subagent-driven-development/implementer-prompt.md" <<'MD'
Write your full report to [REPORT_FILE] in the plan's scratch dir.
Never delete or move it, including any directory you did not create.
Commit proof: `git status --short` is empty after the final commit.
Commit proof: `git show --stat HEAD` names the files this task changed.
MD

cat > "$tmp/skills/build/executing-plans/SKILL.md" <<'MD'
---
name: executing-plans
description: executes plans inline
---

### Plan facts

    git ls-remote --tags origin

Read the registry at `https://pypi.org/pypi/<dist>/json`.
Record one ledger line for the read. Never retag a spent number.

    work-queue claim --stage agent:build --issue <n>

Record status in `$(ai-path sdd --name <plan-name>)/progress.md`. Never create `progress.md` in the plan directory.
A worktree's `.ai/` is a symlink to the main checkout's. Never delete or move it.
If missing, or no reviewer can be dispatched, self-review the diff.
Use `artefact plan progress` for every ledger write. Run `artefact plan verify <plan-dir>` before Task 1.
MD

cat > "$tmp/skills/build/git-worktrees/SKILL.md" <<'MD'
---
name: git-worktrees
description: isolates the work
---

No `.ai/` link is created inside a worktree.
MD

cat > "$tmp/skills/define/intent-to-scopes/SKILL.md" <<'MD'
---
name: intent-to-scopes
description: cuts intents into slices
---

Link each slice as a child of the epic. Tracked as sub-issues of this epic.
Render with `artefact format --kind intent --target file` and `artefact format --kind slice --target issue` and `artefact format --kind intent-epic --target issue`.
Fallback, for a run with no tool.
Fields: slug, revision, updated, epic, triage.
Sections: What it is, Who it is for, Why now, Success, Non-negotiables, Never, Hard limits, Fog, Slices, Out of scope, Revisions.
Slice sections: Outcome, Boundary, Depends on, Intent, Why this slice exists.
Epic body tokens: **Intent file**, **Epic**, **Slices**, **Pick up next**.
MD

cat > "$tmp/skills/intake/triage/SKILL.md" <<'MD'
---
name: triage
description: routes inbound reports
---

Link each child as a child of one umbrella parent. Link each ticketed proposal as a child of the retro parent.
Report the URL from `work-queue url --issue <n>`.
Render with `artefact format --kind scope --target issue`.
Fallback, for a run with no tool. Sections: Outcome, Boundary, Triage Notes, Further Notes.
MD

cat > "$tmp/skills/intake/capture/SKILL.md" <<'MD'
---
name: capture
description: files findings for later
---

Link each finding as a child of the review parent.
Render with `artefact format --kind inbox --target issue`.
Fallback, for a run with no tool. Sections: What, Where seen, Why not now.
MD

cat > "$tmp/skills/review/code-review/SKILL.md" <<'MD'
---
name: code-review
description: reviews a diff
---

Link each finding ticket as a child of the review parent.
When no reviewer can be dispatched, self-review the diff.
MD

cat > "$tmp/skills/review/code-review/references/review-playbook.md" <<'MD'
# Review playbook

Freeze with `artefact review freeze`.
Check with `artefact review check-ledger`.
Settle with `artefact review settle`.
Status with `artefact review status`.
MD

cat > "$tmp/skills/ship/retrospective/SKILL.md" <<'MD'
---
name: retrospective
description: records cycle lessons
---

Link each ticketed proposal as a child of the retro parent.
Render with `artefact format --kind retro-incident --target file` and `artefact format --kind retro-cycle --target file`.
Fallback, for a run with no tool. Fields: proposals.
Incident tokens: **What broke**, **Root cause**, **How it got in**, **Guardrail proposal**.
Cycle tokens: **Went well**, **Went wrong**, **Root pattern**, **Proposals**.
MD

cat > "$tmp/skills/define/spec-to-issue/SKILL.md" <<'MD'
---
name: spec-to-issue
description: publishes a spec onto an issue
---

### 7. Record the triage decision

    work-queue kind --issue <n> --to kind:<value>
    work-queue priority --issue <n> --to priority:<value>
    work-queue comment --issue <n> --body-file <file> --marker triage --dry-run

<!-- triage: route=agent:plan | reject=- -->

Park the issue at human:triage when no priority value is present. Reason: priority undecided.
- issue URL: `work-queue url --issue <n>`
Render with `artefact format --kind spec --target issue`.
MD

cat > "$tmp/skills/define/spec-to-issue/references/spec-format.md" <<'MD'
# The spec format

Fallback list, for a run with no tool: topic, status, gate, repo, issue, revision, base, touches.
Fallback section list, in order: Problem Statement, Solution, User Stories, Implementation Decisions, Seams, Testing Decisions, Out of Scope, Further Notes, Revisions.
MD

cat > "$tmp/skills/ship/finish-branch/SKILL.md" <<'MD'
---
name: finish-branch
description: finishes a branch
---

```bash
skill-msg question --id Q4a --title "Capture a demo?" --option "Yes" --option "No" --default B
skill-msg question --id Q4 \
  --option "Merge back to <base-branch> locally" \
  --option "Push as new branch and create a Pull Request" \
  --default C
```
MD

cat > "$tmp/skills/define/spec-from-issue/SKILL.md" <<'MD'
---
name: spec-from-issue
description: writes a spec from an issue
---

Report the URL from `work-queue url --issue <n>`.
Render with `artefact format --kind spec --target file`.
MD

cat > "$tmp/skills/define/spec-from-issue/references/spec-format.md" <<'MD'
# The spec format

Fallback list, for a run with no tool: topic, status, gate, repo, issue, revision, base, touches.
Fallback section list, in order: Problem Statement, Solution, User Stories, Implementation Decisions, Seams, Testing Decisions, Out of Scope, Further Notes, Revisions.
MD

cat > "$tmp/skills/plan/architect/SKILL.md" <<'MD'
---
name: architect
description: writes a spec
---

skill-msg report
ai-path brainstorm
MD

cat > "$tmp/skills/plan/arena/SKILL.md" <<'MD'
---
name: arena
description: proves a change
---

skill-msg report
ai-path evidence
artefact proof run
MD

cp -R "$tmp/skills" "$pristine/skills"
restore() { rm -rf "$tmp/skills"; cp -R "$pristine/skills" "$tmp/skills"; }
run_gate() { out=$(python3 "$tmp/scripts/validate_skills.py" "$@" 2>&1); code=$?; }

run_gate; check "clean tree passes" "$code" "0"
check_contains "clean tree reports all fake skills" "$out" "14 skills pass"

run_gate --skill writing-plans
check "--skill filter passes clean tree" "$code" "0"

# Hole 1: a bare progress.md with no sdd/scratch qualifier on the line.
printf 'Record status in `progress.md`.\n' >> "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "bare progress.md fails the gate" "$code" "1"
check_contains "failure names the bare progress.md" "$out" 'bare `progress.md`'
restore

# Hole 3: the claim-first heading disappears from subagent-driven-development.
grep -v "Claim first" "$pristine/skills/build/subagent-driven-development/SKILL.md" \
  > "$tmp/skills/build/subagent-driven-development/SKILL.md"
run_gate; check "missing claim-first heading fails the gate" "$code" "1"
check_contains "failure names the lost claim contract" "$out" "## Claim first"
restore

# Hole 3b: the claim receipt line disappears from subagent-driven-development.
grep -v "Claim: #<n> at agent:build" "$pristine/skills/build/subagent-driven-development/SKILL.md" \
  > "$tmp/skills/build/subagent-driven-development/SKILL.md"
run_gate; check "missing claim receipt fails the gate" "$code" "1"
check_contains "failure names the lost receipt contract" "$out" "Claim: #<n> at agent:build"
restore

# Hole 2: the implementer-prompt report-file sentence loses its scratch dir.
grep -v "scratch dir" "$pristine/skills/build/subagent-driven-development/implementer-prompt.md" \
  > "$tmp/skills/build/subagent-driven-development/implementer-prompt.md"
run_gate; check "missing report-file contract fails the gate" "$code" "1"
check_contains "failure names the lost report contract" "$out" "[REPORT_FILE]"
restore

# Executing-plans loses its never-in-plan-directory contract.
grep -v "Never create" "$pristine/skills/build/executing-plans/SKILL.md" \
  > "$tmp/skills/build/executing-plans/SKILL.md"
run_gate; check "missing executing-plans contract fails the gate" "$code" "1"
check_contains "failure reports a lost contract token" "$out" "behaviour contract lost"
restore

run_gate; check "restored tree passes again" "$code" "0"

# Hole 6: the plan-facts step disappears from executing-plans.
grep -v "Plan facts" "$pristine/skills/build/executing-plans/SKILL.md" \
  > "$tmp/skills/build/executing-plans/SKILL.md"
run_gate; check "missing plan-facts heading fails the gate" "$code" "1"
check_contains "failure names the lost plan-facts token" "$out" "### Plan facts"
restore

# Hole 6b: the origin tag read disappears from subagent-driven-development.
grep -v "ls-remote" "$pristine/skills/build/subagent-driven-development/SKILL.md" \
  > "$tmp/skills/build/subagent-driven-development/SKILL.md"
run_gate; check "missing tag read fails the gate" "$code" "1"
check_contains "failure names the lost tag read" "$out" "git ls-remote --tags origin"
restore

# Hole 4: writing-plans loses its worktree-neutral root form.
grep -v "show-toplevel" "$pristine/skills/plan/writing-plans/SKILL.md" \
  > "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "missing neutral-root contract fails the gate" "$code" "1"
check_contains "failure names the lost neutral-root contract" "$out" 'cd "$(git rev-parse --show-toplevel)"'
restore

# Hole 5: subagent-driven-development loses its dispatch-shape smoke test.
grep -v "same dispatch shape" "$pristine/skills/build/subagent-driven-development/SKILL.md" \
  > "$tmp/skills/build/subagent-driven-development/SKILL.md"
run_gate; check "missing dispatch-shape contract fails the gate" "$code" "1"
check_contains "failure names the lost dispatch-shape contract" "$out" "same dispatch shape"
restore

# STE prose ratchet: a semicolon in a skill file fails, and a baseline of N
# tolerates exactly N.
printf 'Use this; then wait.\n' >> "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "semicolon in prose fails the gate" "$code" "1"
check_contains "failure names the STE rule" "$out" "hard STE violations"
check_contains "failure names the semicolon" "$out" "semicolon"

python3 - "$tmp/scripts/validate_skills.py" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); t = p.read_text()
anchor = '"skills/writing/unslop/SKILL.md": 9,\n'
assert anchor in t, 'baseline anchor missing'
p.write_text(t.replace(anchor, anchor + '    "skills/plan/writing-plans/SKILL.md": 1,\n'))
PY
run_gate; check "baseline of 1 tolerates one violation" "$code" "0"
printf 'Use that; then wait.\n' >> "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "a second violation exceeds the baseline" "$code" "1"
check_contains "failure names the baseline" "$out" "baseline 1"
reset_gate
restore
run_gate; check "restored tree passes after the STE cases" "$code" "0"

# The ratchet is an equality, not a ceiling: slack must be given back.
python3 - "$tmp/scripts/validate_skills.py" <<'PY2'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); t = p.read_text()
anchor = '"skills/writing/unslop/SKILL.md": 9,\n'
assert anchor in t, 'baseline anchor missing'
p.write_text(t.replace(anchor, anchor + '    "skills/plan/writing-plans/SKILL.md": 2,\n'))
PY2
run_gate; check "a stale baseline fails the gate" "$code" "1"
check_contains "failure names the stale baseline" "$out" "is stale"
reset_gate
restore
run_gate; check "restored tree passes after the stale-baseline case" "$code" "0"

# Interpolation check: a flat kind resolved to a directory fails the gate, an
# allowed tree kind passes, and the baseline is an equality in both directions.
printf 'Save it to `$(ai-path specs)/x.md`.\n' \
  >> "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "a flat-kind interpolation fails the gate" "$code" "1"
check_contains "failure names the flat kind" "$out" "flat-kind interpolations"
restore
run_gate; check "restored tree passes after the flat-kind case" "$code" "0"

printf 'Read `$(ai-path plans)/<dir>/00-index.md`.\n' \
  >> "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "an allowed tree kind passes the gate" "$code" "0"
restore

printf 'Read `$(ai-path brainstorm)/<session>/content`.\n' \
  >> "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "the brainstorm tree kind passes the gate" "$code" "0"
restore

python3 - "$tmp/scripts/validate_skills.py" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); t = p.read_text()
anchor = 'INTERP_BASELINE: dict[str, int] = {\n'
assert anchor in t, 'interpolation baseline anchor missing'
p.write_text(t.replace(anchor, anchor
             + '    "skills/plan/writing-plans/SKILL.md": 1,\n', 1))
PY
printf 'Save it to `$(ai-path specs)/x.md`.\n' \
  >> "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "an interpolation baseline of 1 tolerates one site" "$code" "0"
printf 'Read `$(ai-path retros)/y.md`.\n' \
  >> "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "a second flat-kind site exceeds the baseline" "$code" "1"
check_contains "failure names the interpolation baseline" "$out" "baseline 1"
reset_gate
restore

python3 - "$tmp/scripts/validate_skills.py" <<'PY2'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); t = p.read_text()
anchor = 'INTERP_BASELINE: dict[str, int] = {\n'
assert anchor in t, 'interpolation baseline anchor missing'
p.write_text(t.replace(anchor, anchor
             + '    "skills/plan/writing-plans/SKILL.md": 1,\n', 1))
PY2
run_gate; check "a stale interpolation baseline fails the gate" "$code" "1"
check_contains "failure names the stale baseline" "$out" "is stale"
reset_gate
restore
run_gate; check "restored tree passes after the interpolation cases" "$code" "0"

# The parent-.ai guard: a rewrite that drops the ban must fail the gate.
echo "parent .ai guard"
drop_needle() { # $1 file under the temp repo, $2 the needle line to delete
  python3 - "$tmp/skills/$1" "$2" <<'NOPY'
import sys
from pathlib import Path
p = Path(sys.argv[1])
p.write_text("".join(l for l in p.read_text().splitlines(keepends=True) if sys.argv[2] not in l))
NOPY
}
reset_gate
restore
drop_needle build/subagent-driven-development/implementer-prompt.md "including any directory you did not create"
run_gate; check "a lost prompt needle exits 1" "$code" "1"
check_contains "the refusal names the prompt file" "$out" "implementer-prompt.md"
check_contains "the refusal names the lost token" "$out" "including any directory you did not create"
reset_gate
restore
drop_needle build/executing-plans/SKILL.md "Never delete or move it"
run_gate; check "a lost isolation needle exits 1" "$code" "1"
check_contains "the refusal names the skill file" "$out" "executing-plans/SKILL.md"
reset_gate
restore
drop_needle build/executing-plans/SKILL.md "no reviewer can be dispatched"
run_gate; check "a lost review-fallback needle exits 1" "$code" "1"
check_contains "the refusal names executing-plans" "$out" "executing-plans/SKILL.md"
check_contains "the refusal names the fallback token" "$out" "no reviewer can be dispatched"

# The commit-proof guard: dropping either git proof token must fail the gate.
echo "commit proof guard"
reset_gate
restore
drop_needle build/subagent-driven-development/implementer-prompt.md "git status --short"
run_gate; check "a lost status-proof needle exits 1" "$code" "1"
check_contains "the refusal names the prompt file" "$out" "implementer-prompt.md"
check_contains "the refusal names the lost status token" "$out" "git status --short"
reset_gate
restore
drop_needle build/subagent-driven-development/implementer-prompt.md "git show --stat HEAD"
run_gate; check "a lost stat-proof needle exits 1" "$code" "1"
check_contains "the refusal names the prompt file" "$out" "implementer-prompt.md"
check_contains "the refusal names the lost stat token" "$out" "git show --stat HEAD"
reset_gate
restore

# The no-link rule: a rewrite that puts the link back must fail the gate.
echo "no .ai link"
reset_gate
restore
drop_needle build/git-worktrees/SKILL.md "No \`.ai/\` link is created"
run_gate; check "a lost no-link needle exits 1" "$code" "1"
check_contains "the refusal names the worktree skill" "$out" "git-worktrees/SKILL.md"

# Message and URL contract needles fail when lost.
echo "message and URL contracts"
reset_gate
for pair in \
  "ship/finish-branch/SKILL.md|skill-msg question --id Q4a" \
  "ship/finish-branch/SKILL.md|--option \"Push as new branch and create a Pull Request\"" \
  "intake/triage/SKILL.md|work-queue url --issue <n>" \
  "define/spec-from-issue/SKILL.md|work-queue url --issue <n>" \
  "define/spec-to-issue/SKILL.md|work-queue url --issue <n>"; do
  file=${pair%%|*}
  needle=${pair#*|}
  restore
  drop_needle "$file" "$needle"
  run_gate
  check "missing needle fails the gate: $needle" "$code" "1"
  check_contains "failure names the lost needle: $needle" "$out" "$needle"
done
reset_gate
restore

# Vendored contract drift: the gate must refuse when one issue-publishing.md copy drifts.
echo "vendored reference copies"
mkdir -p "$tmp/skills/define/spec-from-issue/references" \
         "$tmp/skills/define/spec-to-issue/references" \
         "$tmp/skills/intake/triage/references"
for s in define/spec-from-issue define/spec-to-issue intake/triage; do
  printf '%s\n%s\n%s\n%s\n' '---' "name: $s" 'description: vendored contract stub' '---' \
    > "$tmp/skills/$s/SKILL.md"
  printf '<!-- header for %s -->\n\n# Publishing\n\nShared body.\n' "$s" \
    > "$tmp/skills/$s/references/issue-publishing.md"
done
out=$(python3 "$tmp/scripts/validate_skills.py" 2>&1)
check_contains "identical copies pass" "$out" "every duplicated script is identical"
printf '\nDrift.\n' >> "$tmp/skills/intake/triage/references/issue-publishing.md"
out=$(python3 "$tmp/scripts/validate_skills.py" 2>&1); check "a drifted copy exits 1" "$?" "1"
check_contains "the refusal names the file" "$out" "issue-publishing.md"
check_contains "the refusal names the triage copy" "$out" "intake/triage"

# The link parent guard: a rewrite that drops a link step must fail the gate.
echo "link parent guard"
reset_gate
restore
drop_needle define/intent-to-scopes/SKILL.md "as a child of the epic"
run_gate; check "a lost epic link needle exits 1" "$code" "1"
check_contains "the refusal names the define skill" "$out" "intent-to-scopes/SKILL.md"
reset_gate
restore
drop_needle intake/triage/SKILL.md "child of one umbrella parent"
run_gate; check "a lost umbrella needle exits 1" "$code" "1"
check_contains "the refusal names the triage skill" "$out" "intake/triage/SKILL.md"
reset_gate
restore
drop_needle intake/capture/SKILL.md "child of the review parent"
run_gate; check "a lost capture link needle exits 1" "$code" "1"
check_contains "the refusal names the capture skill" "$out" "intake/capture/SKILL.md"
reset_gate
restore
drop_needle review/code-review/SKILL.md "child of the review parent"
run_gate; check "a lost review link needle exits 1" "$code" "1"
check_contains "the refusal names the review skill" "$out" "review/code-review/SKILL.md"
reset_gate
restore
drop_needle review/code-review/SKILL.md "no reviewer can be dispatched"
run_gate; check "a lost review-fallback needle exits 1" "$code" "1"
check_contains "the refusal names the review skill" "$out" "review/code-review/SKILL.md"
check_contains "the refusal names the fallback token" "$out" "no reviewer can be dispatched"
reset_gate
restore
drop_needle ship/retrospective/SKILL.md "child of the retro parent"
run_gate; check "a lost retro link needle exits 1" "$code" "1"
check_contains "the refusal names the retro skill" "$out" "ship/retrospective/SKILL.md"

# Architect and arena closing-command needles fail when lost.
echo "architect and arena closing commands"
reset_gate
restore
drop_needle plan/architect/SKILL.md "skill-msg report"
run_gate; check "a lost architect report needle exits 1" "$code" "1"
check_contains "the refusal names the architect skill" "$out" "plan/architect/SKILL.md"
check_contains "the refusal names the lost token" "$out" "skill-msg report"
reset_gate
restore
drop_needle plan/architect/SKILL.md "ai-path brainstorm"
run_gate; check "a lost architect brainstorm needle exits 1" "$code" "1"
check_contains "the refusal names the architect skill" "$out" "plan/architect/SKILL.md"
check_contains "the refusal names the lost token" "$out" "ai-path brainstorm"
reset_gate
restore
drop_needle plan/arena/SKILL.md "skill-msg report"
run_gate; check "a lost arena report needle exits 1" "$code" "1"
check_contains "the refusal names the arena skill" "$out" "plan/arena/SKILL.md"
check_contains "the refusal names the lost token" "$out" "skill-msg report"
reset_gate
restore
drop_needle plan/arena/SKILL.md "ai-path evidence"
run_gate; check "a lost arena evidence needle exits 1" "$code" "1"
check_contains "the refusal names the arena skill" "$out" "plan/arena/SKILL.md"
check_contains "the refusal names the lost token" "$out" "ai-path evidence"
reset_gate
restore
drop_needle plan/arena/SKILL.md "artefact proof run"
run_gate; check "a lost arena proof needle exits 1" "$code" "1"
check_contains "the refusal names the arena skill" "$out" "plan/arena/SKILL.md"
check_contains "the refusal names the lost token" "$out" "artefact proof run"
reset_gate
restore

# Nested skill: a SKILL.md below another SKILL.md must fail the gate.
echo "nested skill"
reset_gate
restore
mkdir -p "$tmp/skills/plan/writing-plans/writing-plans"
printf '%s\n%s\n%s\n%s\n' '---' 'name: writing-plans' 'description: nested copy' '---' \
  > "$tmp/skills/plan/writing-plans/writing-plans/SKILL.md"
run_gate; check "a nested SKILL.md fails the gate" "$code" "1"
check_contains "the refusal names the nested path" "$out" "skills/plan/writing-plans/writing-plans/SKILL.md"
rm -rf "$tmp/skills/plan/writing-plans/writing-plans"
run_gate; check "removing the nested copy restores a clean gate" "$code" "0"

# Default marker ratchet: no marker fails, two markers fail, one marker passes.
echo "option default marker"
reset_gate
restore

# An option set with no marker fails.
printf '\n**1. First choice**: do the first thing.\n\n**2. Second choice**: do the second thing.\n' \
  >> "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "an unmarked option set fails the gate" "$code" "1"
check_contains "failure names the option set" "$out" "option set"
check_contains "failure names the default marker" "$out" "[default]"
check_contains "failure names the zero baseline" "$out" "baseline 0"
restore

# Two markers on one set fail. The baseline does not excuse a double default.
printf '\n**1. First [default]**: do the first thing.\n\n**2. Second [default]**: do the second thing.\n' \
  >> "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "two default markers fail the gate" "$code" "1"
check_contains "failure names the marker count" "$out" "[default] markers"
check_contains "failure names the single-marker rule" "$out" "exactly one"
restore

# Exactly one marker passes.
printf '\n**1. First [default]**: do the first thing.\n\n**2. Second**: do the second thing.\n' \
  >> "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "a marked option set passes the gate" "$code" "0"
restore
run_gate; check "restored tree passes after the default cases" "$code" "0"

# The triage record: a lost marker line must fail the gate.
echo "triage record contract"
reset_gate
restore
grep -v "triage: route=agent:plan" "$pristine/skills/define/spec-to-issue/SKILL.md" \
  > "$tmp/cut"; cp "$tmp/cut" "$tmp/skills/define/spec-to-issue/SKILL.md"
run_gate; check "a lost marker line exits 1" "$code" "1"
check_contains "the refusal names the lost behaviour contract" "$out" "behaviour contract lost"
check_contains "the refusal names the marker line" "$out" "triage: route=agent:plan"
restore

# The step heading: folding the step back into the move must fail the gate.
grep -v "### 7. Record the triage decision" "$pristine/skills/define/spec-to-issue/SKILL.md" \
  > "$tmp/cut"; cp "$tmp/cut" "$tmp/skills/define/spec-to-issue/SKILL.md"
run_gate; check "a lost triage step heading exits 1" "$code" "1"
check_contains "the refusal names the lost behaviour contract" "$out" "behaviour contract lost"
check_contains "the refusal names the heading" "$out" "### 7. Record the triage decision"
restore
run_gate; check "restored tree passes after the triage record cases" "$code" "0"

# format fallback contract: missing heading and full template fence
echo "format fallback contract"
restore
# mutated fallback heading: writing-plans fallback is missing Tasks
cat > "$tmp/skills/plan/writing-plans/SKILL.md" <<'MD'
---
name: writing-plans
description: writes plans
---

Status lives in `$(ai-path sdd --name <plan-name>)/progress.md`.
Record status there, never in this plan directory.
Never write execution state into the plan directory.
Plan commands: `artefact plan create`, `artefact plan check`, `artefact plan seal`, `artefact plan verify`, `artefact plan archive`.
Render with `artefact format --kind plan-index --target file` and `artefact format --kind plan-task --target file`.
Fallback sections in order: Global Constraints, Conventions. Fields: issue, stage.
Fallback task blocks: **Depends on:**, **Files:**, **Interfaces:**, **Non-goals:**.
Root form: `cd "$(git rev-parse --show-toplevel)"`. Never an absolute checkout path.
MD
run_gate; check "a mutated fallback heading exits 1" "$code" "1"
check_contains "the refusal names the missing heading" "$out" "fallback missing heading"
restore

# full template fence: spec-format.md contains a fenced template with 4+ kind headings
cat > "$tmp/skills/define/spec-from-issue/references/spec-format.md" <<'MD'
# The spec format

Fallback list, for a run with no tool: topic, status, gate, repo, issue, revision, base, touches.
Fallback section list, in order: Problem Statement, Solution, User Stories, Implementation Decisions, Seams, Testing Decisions, Out of Scope, Further Notes, Revisions.

```markdown
## Problem Statement
## Solution
## User Stories
## Implementation Decisions
```
MD
run_gate; check "a full template fence exits 1" "$code" "1"
check_contains "the refusal names full template" "$out" "full template reintroduced"
restore

# Vendored spec-format drift: the gate compares bodies from the first heading.
echo "vendored spec-format copies"
restore
mkdir -p "$tmp/skills/define/grill-to-spec/references" \
         "$tmp/skills/define/spec-from-issue/references" \
         "$tmp/skills/define/spec-to-issue/references"
cat > "$tmp/skills/define/grill-to-spec/SKILL.md" <<'MD'
---
name: grill-to-spec
description: writes a spec from a chat
---

Stops at the spec file.
Render with `artefact format --kind spec --target file`.
MD
for s in define/grill-to-spec define/spec-from-issue define/spec-to-issue; do
  cat > "$tmp/skills/$s/references/spec-format.md" <<MD
<!-- provenance for $s -->

# The spec format

Wrong header for $s.

## Shared

Fallback list, for a run with no tool: topic, status, gate, repo, issue, revision, base, touches.
Fallback section list, in order: Problem Statement, Solution, User Stories, Implementation Decisions, Seams, Testing Decisions, Out of Scope, Further Notes, Revisions.
MD
done
run_gate; check "different top headers pass" "$code" "0"
check_contains "the shared spec-format body passes" "$out" "every duplicated script is identical"
printf '\nDrift.\n' >> "$tmp/skills/define/spec-to-issue/references/spec-format.md"
run_gate; check "a drifted spec-format copy exits 1" "$code" "1"
check_contains "the spec-format refusal names the file" "$out" "spec-format.md"
check_contains "the spec-format refusal names the copy" "$out" "define/spec-to-issue"
out=$(python3 "$tmp/scripts/validate_skills.py" --skill grill-to-spec 2>&1); check "the fast command names the drift" "$?" "1"
check_contains "the fast command reports spec-format drift" "$out" "spec-format.md"
restore

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
