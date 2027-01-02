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
  "$tmp/skills/build/test-plan" \
  "$tmp/skills/build/executing-plans" \
  "$tmp/skills/build/git-worktrees" \
  "$tmp/skills/define/intent-to-scopes" \
  "$tmp/skills/intake/triage" \
  "$tmp/skills/intake/capture" \
  "$tmp/skills/review/code-review" \
  "$tmp/skills/review/code-review/references" \
  "$tmp/skills/review/no-comments" \
  "$tmp/skills/ship/retrospective" \
  "$tmp/skills/define/spec-to-issue" \
  "$tmp/skills/define/spec-to-issue/references" \
  "$tmp/skills/ship/finish-branch" \
  "$tmp/skills/define/spec-from-issue" \
  "$tmp/skills/define/spec-from-issue/references" \
  "$tmp/skills/plan/architect" \
  "$tmp/skills/plan/arena" \
  "$tmp/skills/plan/pack-to-issues"
for d in build/test-driven-development/references define/grill-to-spec review/dual-blind-review review/security-review review/verify-completion ship/demo-evidence ship/ship ship/release knowledge/documentation-and-adrs plan/master-plan intake/triage/references; do
  mkdir -p "$tmp/skills/$d"
done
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
             '    "skills/intake/triage/SKILL.md": 11,\n',
             '    "skills/intake/triage/references/routes.md": 6,\n',
             '    "skills/intake/capture/SKILL.md": 7,\n',
             '    "skills/knowledge/documentation-and-adrs/SKILL.md": 5,\n'):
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

Status lives in `$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)/progress.md`.
Record status there, never in this plan directory.
Never write execution state into the plan directory.
Plan commands: `artefact plan create`, `artefact plan check`, `artefact plan seal`.
Scratch issues: print the resolved repo before the first write and each created issue number before later use.
End with `gh issue delete --yes`, never `gh issue close`. Say no test can reach the behaviour.
Chronicle `plan-sealed` before the move to `agent:build`.
Render with `artefact format --kind plan-index --target file`, same form for `plan-task`.
Fallback sections in order: Global Constraints, Conventions, Tasks. Fields: issue, stage.
Fallback task blocks: **Depends on:**, **Files:**, **Interfaces:**, **Non-goals:**.
Root form: `cd "$(git rev-parse --show-toplevel)"`. Never an absolute checkout path.
Every exclusion lands in neither as planned work.
Acceptance: every task carries an `**Acceptance:**` line naming the SC IDs it covers.
Plan check fails on a criterion no task cites.
`**Derived criteria:**` sits in the header.
Derived criteria. The SC list is a floor, not a ceiling.
MD

cat > "$tmp/skills/build/test-plan/SKILL.md" <<'MD'
---
name: test-plan
description: decides what to test
---

Derived criteria in a plan index count as a criteria source.
- A test with no SC and no derived-criteria line behind it.
MD

cat > "$tmp/skills/build/subagent-driven-development/SKILL.md" <<'MD'
---
name: subagent-driven-development
description: runs plans with subagents
---

## Claim first

    uvx --from chewcw-work-queue@latest work-queue claim --stage agent:build --issue <n>

A handoff in this session is the named input. Take it with no which-plan ask.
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
Use `uvx --from chewcw-artefact@latest artefact plan progress` for every ledger write. Run `uvx --from chewcw-artefact@latest artefact plan verify <plan-dir>` before Task 1.
Freeze the diff with `uvx --from chewcw-artefact@latest artefact review freeze` before dispatching the reviewer.
MD

cat > "$tmp/skills/build/subagent-driven-development/implementer-prompt.md" <<'MD'
Write your full report to [REPORT_FILE] in the plan's scratch dir.
Never delete or move it, including any directory you did not create.
Commit proof: `git status --short` is empty after the final commit.
Commit proof: `git show --stat HEAD` names the files this task changed.
Run the full suite and every build command under a timeout. The
dispatch names the timeout value for this task. If a test command
already has a timeout, skip the wrapper. Do not set a second timeout
on one command. On timeout, report the blocked command and stop. Use
`DONE_WITH_CONCERNS` only when the rest of the work is complete and
focused runs prove it. Otherwise report `BLOCKED`.
Never report the full suite green after a timeout.
Did I delete each new comment unless an exception covers it, or code can say it alone?
Did I reuse existing code and the standard library before writing new code?
MD

cat > "$tmp/skills/build/subagent-driven-development/task-reviewer-prompt.md" <<'MD'
Each new comment deleted, or kept under a named exception with the exception stated?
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

    uvx --from chewcw-work-queue@latest work-queue claim --stage agent:build --issue <n>

Record status in `$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)/progress.md`. Never create `progress.md` in the plan directory.
A worktree's `.ai/` is a symlink to the main checkout's. Never delete or move it.
If missing, or no reviewer can be dispatched, self-review the diff.
Use `uvx --from chewcw-artefact@latest artefact plan progress` for every ledger write. Run `uvx --from chewcw-artefact@latest artefact plan verify <plan-dir>` before Task 1.
MD
printf '%s\n' \
  'On timeout, report the blocked command and stop.' \
  'Never report the full suite green after a timeout.' \
  'Before marking a task complete, delete each new comment unless an exception covers it.' \
  >> "$tmp/skills/build/executing-plans/SKILL.md"

cat > "$tmp/skills/build/git-worktrees/SKILL.md" <<'MD'
---
name: git-worktrees
description: isolates the work
---

No link to them is created inside a worktree.
MD

cat > "$tmp/skills/define/intent-to-scopes/SKILL.md" <<'MD'
---
name: intent-to-scopes
description: cuts intents into slices
---

Link each slice as a child of the epic. Tracked as sub-issues of this epic.
Render with `uvx --from chewcw-artefact@latest artefact format --kind intent --target file` and `uvx --from chewcw-artefact@latest artefact format --kind slice --target issue` and `uvx --from chewcw-artefact@latest artefact format --kind intent-epic --target issue`.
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
A parked draft changes the report. Ask the light scope questions in the brief. Entry B checked any parked draft.
Report the URL from `uvx --from chewcw-work-queue@latest work-queue url --issue <n>`.
Render with `uvx --from chewcw-artefact@latest artefact format --kind scope --target issue`.
Fallback, for a run with no tool. Sections: Outcome, Boundary, Triage Notes, Further Notes.
MD

cat > "$tmp/skills/intake/capture/SKILL.md" <<'MD'
---
name: capture
description: files findings for later
---

Link each finding as a child of the review parent.
Render with `uvx --from chewcw-artefact@latest artefact format --kind inbox --target issue`.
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

Freeze with `uvx --from chewcw-artefact@latest artefact review freeze`.
Check with `uvx --from chewcw-artefact@latest artefact review check-ledger`.
Settle with `uvx --from chewcw-artefact@latest artefact review settle`.
Status with `uvx --from chewcw-artefact@latest artefact review status`.
Fix each unjustified new comment before merge.
MD

cat > "$tmp/skills/review/no-comments/SKILL.md" <<'MD'
---
name: no-comments
description: deletes comments
---

If no subagent can be dispatched, run the cleanup pass yourself.
MD

cat > "$tmp/skills/ship/retrospective/SKILL.md" <<'MD'
---
name: retrospective
description: records cycle lessons
---

Link each ticketed proposal as a child of the retro parent.
Render with `uvx --from chewcw-artefact@latest artefact format --kind retro-incident --target file` and `uvx --from chewcw-artefact@latest artefact format --kind retro-cycle --target file`.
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

    uvx --from chewcw-work-queue@latest work-queue kind --issue <n> --to kind:<value>
    uvx --from chewcw-work-queue@latest work-queue priority --issue <n> --to priority:<value>
    uvx --from chewcw-work-queue@latest work-queue comment --issue <n> --body-file <file> --marker triage --dry-run

<!-- triage: route=human:approve | reject=- -->

Park the issue at human:triage when no priority value is present. Reason: priority undecided.
- issue URL: `uvx --from chewcw-work-queue@latest work-queue url --issue <n>`
Render with `uvx --from chewcw-artefact@latest artefact format --kind spec --target issue`.
A body with no `## Success Criteria` heading is not a spec.
MD

cat > "$tmp/skills/define/spec-to-issue/references/spec-format.md" <<'MD'
# The spec format

Fallback list, for a run with no tool: topic, status, gate, repo, issue, revision, base, touches.
Fallback section list, in order: Intent, Problem Statement, Solution, User Stories, Success Criteria, Implementation Decisions, Seams, Testing Decisions, Out of Scope, Further Notes, Revisions.
Only item sections carry IDs.
- US-<n>: As an <actor>
- DEC-<n>: <decision in one line>
- SM-<n>: <seam in one line>
- TD-<n>: <testing decision in one line>
Every bullet carries an OOS ID first.
- OOS-1: Nothing is excluded.
MD

cat > "$tmp/skills/ship/finish-branch/SKILL.md" <<'MD'
---
name: finish-branch
description: finishes a branch
---
MD

cat > "$tmp/skills/define/spec-from-issue/SKILL.md" <<'MD'
---
name: spec-from-issue
description: writes a spec from an issue
---

Report the URL from `uvx --from chewcw-work-queue@latest work-queue url --issue <n>`.
Render with `uvx --from chewcw-artefact@latest artefact format --kind spec --target file`.
Then post the decision comment, park, and report the list and resume order. Default: park unless the human picks the chat ask.
MD

printf 'yes or change question\ndecision comment\nuvx --from chewcw-work-queue@latest work-queue move --issue <n> --to agent:spec\nnext unused number\nSilence keeps the park\nsame park block in chat\nrecord-out-of-scope --spec <spec-file>\nthrough the `capture` skill\nEvery functional claim carries a Success Criteria bullet with a stable SC ID.\nEvery item bullet in User Stories carries its section ID.\n' > "$tmp/skills/define/spec-from-issue/references/gate.md"
mkdir -p "$tmp/skills/define/grill-to-spec/references"
printf 'record-out-of-scope --spec <spec-file>\nthrough the `capture` skill\nEvery functional claim carries a Success Criteria bullet with a stable SC ID.\nEvery item bullet in User Stories carries its section ID.\n' > "$tmp/skills/define/grill-to-spec/references/gate.md"

cat > "$tmp/skills/define/spec-from-issue/references/spec-format.md" <<'MD'
# The spec format

Fallback list, for a run with no tool: topic, status, gate, repo, issue, revision, base, touches.
Fallback section list, in order: Intent, Problem Statement, Solution, User Stories, Success Criteria, Implementation Decisions, Seams, Testing Decisions, Out of Scope, Further Notes, Revisions.
Only item sections carry IDs.
- US-<n>: As an <actor>
- DEC-<n>: <decision in one line>
- SM-<n>: <seam in one line>
- TD-<n>: <testing decision in one line>
Every bullet carries an OOS ID first.
- OOS-1: Nothing is excluded.
MD

cat > "$tmp/skills/plan/architect/SKILL.md" <<'MD'
---
name: architect
description: writes a spec
---

uvx --from chewcw-ai-path@latest ai-path brainstorm
MD

cat > "$tmp/skills/plan/arena/SKILL.md" <<'MD'
---
name: arena
description: proves a change
---

uvx --from chewcw-ai-path@latest ai-path evidence
uvx --from chewcw-artefact@latest artefact proof run
MD

cat > "$tmp/skills/plan/pack-to-issues/SKILL.md" <<'MD'
---
name: pack-to-issues
description: publishes a pack as issues
---

Link each ticket as a child of the epic.
MD

MSG_NOTE='Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report.'
add_msg() {
  dir=$1; shift
  printf '\n%s\n' "$MSG_NOTE" >> "$tmp/skills/$dir/SKILL.md"
  for t in "$@"; do printf 'skill-msg render %s\n' "$t" >> "$tmp/skills/$dir/SKILL.md"; done
}
add_call() { printf 'skill-msg render %s\n' "$2" >> "$tmp/skills/$1"; }
add_chain() { printf '%s\n' "$2" >> "$tmp/skills/$1"; }
for spec in build/test-driven-development define/grill-to-spec review/dual-blind-review review/security-review review/verify-completion ship/demo-evidence ship/ship; do name=${spec##*/}; printf '%s\n' '---' "name: $name" "description: fake $name" '---' > "$tmp/skills/$spec/SKILL.md"; done
printf 'uvx --from chewcw-artefact@latest artefact review freeze\n' >> "$tmp/skills/review/security-review/SKILL.md"
printf 'uvx --from chewcw-artefact@latest artefact review freeze\nuvx --from chewcw-artefact@latest artefact review check-ledger\n' >> "$tmp/skills/review/dual-blind-review/SKILL.md"
printf '# Entry gate\n' > "$tmp/skills/build/test-driven-development/references/entry-gate.md"
printf '# Routes\ndecision comment\nuvx --from chewcw-work-queue@latest work-queue move --issue <n> --to agent:spec\n' > "$tmp/skills/intake/triage/references/routes.md"
add_msg plan/architect architect-close; add_msg plan/arena arena-close
add_msg build/executing-plans executing-plans-isolation executing-plans-isolation-protected executing-plans-isolated-line; add_msg build/git-worktrees git-worktrees-workspace-on-branch git-worktrees-workspace-detached
add_msg build/test-driven-development test-driven-development-entry-gate test-driven-development-gate-receipt; add_msg define/grill-to-spec grill-to-spec-design-question grill-to-spec-spec-gate grill-to-spec-design-closed
add_msg define/intent-to-scopes intent-to-scopes-design-question intent-to-scopes-slice-set intent-to-scopes-publish-report; add_msg define/spec-from-issue spec-from-issue-report spec-from-issue-park-question; add_msg define/spec-to-issue spec-to-issue-report
add_msg intake/capture capture-issue-body; add_msg intake/triage triage-brief triage-issue-body triage-marker-comment triage-report; add_msg review/code-review
add_msg review/dual-blind-review dual-blind-review-judge-report dual-blind-review-verdict; add_msg review/security-review security-review-threat-model security-review-finding; add_msg review/verify-completion verify-completion-report
add_msg ship/demo-evidence demo-evidence-report; add_msg ship/ship pr-body; add_msg ship/finish-branch finish-branch-tests-failing finish-branch-discard finish-branch-keep finish-branch-summary
add_chain ship/finish-branch/SKILL.md "skill-msg chain start"; add_chain ship/finish-branch/SKILL.md "skill-msg chain answer"; add_chain ship/finish-branch/SKILL.md "skill-msg chain next"
add_chain ship/finish-branch/SKILL.md "<skill-directory>/assets/chain-q4.json"; add_chain ship/finish-branch/SKILL.md "<skill-directory>/assets/chain-q4-detached.json"
mkdir -p "$tmp/skills/ship/finish-branch/assets"
printf '%s\n' '{"template":"finish-branch-q4"}' > "$tmp/skills/ship/finish-branch/assets/chain-q4.json"
printf '%s\n' '{"template":"finish-branch-q4-detached"}' > "$tmp/skills/ship/finish-branch/assets/chain-q4-detached.json"
add_call build/test-driven-development/references/entry-gate.md test-driven-development-entry-gate; add_call build/test-driven-development/references/entry-gate.md test-driven-development-gate-receipt; add_call intake/triage/references/routes.md triage-question-body; add_call intake/triage/references/routes.md triage-needs-info; add_call intake/triage/references/routes.md triage-marker-comment; add_call intake/triage/references/routes.md triage-close-comment; add_call review/code-review/references/review-playbook.md code-review-finding

# Format-contract fixtures for skills whose fake SKILL.md was overwritten above.
printf '%s\n' \
  'Render with `uvx --from chewcw-artefact@latest artefact format --kind inline --target file`.' \
  'Render with `uvx --from chewcw-artefact@latest artefact format --kind gate --target issue`.' \
  'Fallback, for a run with no tool. Inline sections: Objective, Boundary, Success criteria, Testing, Tasks. Fields: topic, status, repo, date. Gate sections: Outcome, Boundary, Notes.' \
  >> "$tmp/skills/build/test-driven-development/SKILL.md"
printf '%s\n' \
  'On timeout, report the blocked command and stop.' \
  'Never report the full suite green after a timeout.' \
  >> "$tmp/skills/build/test-driven-development/SKILL.md"
printf '%s\n' \
  'uvx --from chewcw-artefact@latest artefact format --kind gate --target issue' \
  'uvx --from chewcw-artefact@latest artefact format --kind inbox --target file --body-only' \
  'Fallback sections, for a run with no tool. Gate sections: Outcome, Boundary, Notes. Inbox sections: What, Where seen, Why not now. Fields: status, captured, title, kind.' \
  >> "$tmp/skills/build/test-driven-development/references/entry-gate.md"

mkdir -p "$tmp/skills/define/grill-to-spec/references"
printf '%s\n' \
  'Render with `uvx --from chewcw-artefact@latest artefact format --kind spec --target file`.' \
  >> "$tmp/skills/define/grill-to-spec/SKILL.md"
cat > "$tmp/skills/define/grill-to-spec/references/spec-format.md" <<'MD'
# The spec format

Fallback list, for a run with no tool: topic, status, gate, repo, issue, revision, base, touches.
Fallback section list, in order: Intent, Problem Statement, Solution, User Stories, Success Criteria, Implementation Decisions, Seams, Testing Decisions, Out of Scope, Further Notes, Revisions.
Only item sections carry IDs.
- US-<n>: As an <actor>
- DEC-<n>: <decision in one line>
- SM-<n>: <seam in one line>
- TD-<n>: <testing decision in one line>
Every bullet carries an OOS ID first.
- OOS-1: Nothing is excluded.
MD

printf '%s\n' \
  'Render with `uvx --from chewcw-artefact@latest artefact format --kind evidence-summary --target file`.' \
  'Fallback, for a run with no tool. Tokens: Medium: Surface: Checked: Not checked: Run:' \
  >> "$tmp/skills/ship/demo-evidence/SKILL.md"

printf '%s\n' \
  'Render with `uvx --from chewcw-artefact@latest artefact format --kind pr-body --target issue`.' \
  'Fallback, for a run with no tool. Headings: What, Why, How, Merge, Tests, Review, Evidence.' \
  >> "$tmp/skills/ship/ship/SKILL.md"
printf '%s\n' 'A passed `branch_size` states the counts.' 'Finish-branch passes `merge_strategy` and `drift_result`.' >> "$tmp/skills/ship/ship/SKILL.md"
printf '%s\n' 'Follow `references/pr-format.md` for the format.' >> "$tmp/skills/ship/ship/SKILL.md"
mkdir -p "$tmp/skills/ship/ship/references"
printf '%s\n' \
  '## What' '## Why' '## Closes' '## How' '## Merge' '## Tests' '## Review' \
  '## Spec and plan' '## Version' '## Deviations' '## Evidence' \
  'Preferred merge strategy:' 'revision' 'gate' 'seal' 'pushed' 'published' 'RED' 'GREEN' \
  'One line per criterion names the SC ID.' \
  > "$tmp/skills/ship/ship/references/pr-format.md"
printf '%s\n' 'Fields are `tag_prefix`, `version_file_pattern`, and `release_command`.' >> "$tmp/skills/ship/ship/SKILL.md"
printf '%s\n' 'Run `scripts/verify_release.py` for the answer.' >> "$tmp/skills/ship/ship/SKILL.md"
printf '%s\n' 'Its tests are `scripts/test_verify_release.py`.' >> "$tmp/skills/ship/ship/SKILL.md"
printf '%s\n' 'Follow `references/release-contract.md` for the fields.' >> "$tmp/skills/ship/ship/SKILL.md"
printf '%s\n' 'Without a tag prefix it answers `UNKNOWN`.' >> "$tmp/skills/ship/ship/SKILL.md"
printf '%s\n' 'Run `artefact proof require --plan <plan-dir> --spec <spec-file>` before merge.' >> "$tmp/skills/ship/ship/SKILL.md"
printf '%s\n' '# Release contract' > "$tmp/skills/ship/ship/references/release-contract.md"
mkdir -p "$tmp/skills/ship/ship/scripts"
cp "$here/../skills/ship/ship/scripts/verify_release.py" "$tmp/skills/ship/ship/scripts/verify_release.py"
cp "$here/../skills/ship/ship/scripts/test_verify_release.py" "$tmp/skills/ship/ship/scripts/test_verify_release.py"

printf '%s\n' '`work_queue_version` from `uvx --from chewcw-work-queue@latest work-queue --version`.' >> "$tmp/skills/define/spec-to-issue/SKILL.md"
printf '%s\n' 'Route with `work-queue record-out-of-scope --spec <file>` through the `capture` skill.' >> "$tmp/skills/define/spec-to-issue/SKILL.md"
printf '%s\n' '`work_queue_version` from `uvx --from chewcw-work-queue@latest work-queue --version`.' >> "$tmp/skills/define/spec-from-issue/SKILL.md"
printf '%s\n' '`work_queue_version` from `uvx --from chewcw-work-queue@latest work-queue --version`.' >> "$tmp/skills/intake/triage/SKILL.md"
printf '%s\n' 'include that version in your report' >> "$tmp/skills/intake/capture/SKILL.md"
printf '%s\n' 'include that version in your report' >> "$tmp/skills/review/code-review/SKILL.md"
printf '%s\n' 'include that version in your report' >> "$tmp/skills/review/security-review/SKILL.md"
printf '%s\n' 'Scan added comments' 'undisposed hit blocks' >> "$tmp/skills/review/verify-completion/SKILL.md"
printf '%s\n' 'Run `artefact proof run --spec <spec-file>` for criteria.' >> "$tmp/skills/review/verify-completion/SKILL.md"
printf '%s\n' 'include that version in your report' >> "$tmp/skills/define/grill-to-spec/SKILL.md"
printf '%s\n' 'include that version in your report' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'work-queue link --issue <blocked> --blocked-by <blocker>' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'Intake names the source. You name the source shape first.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'Print FIT VERDICT: with the counts.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'The verdict line cites all three counts.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'A settled doc input skips the interview.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'Write it only for a vague input with no source doc.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'An already split epic is adopted as it stands.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'Count is a result, not a quota.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'Create one parent with `kind:epic` and no queue label.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'Give one verdict per piece, cheapest rung first.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'Verdict against the source record on the parent.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'Ticket only the pieces bounded today.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'Give the fit verdict at intake first.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'A named tool is a plan decision here.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'Delegation is not an answer today.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'The report carries this took line now.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'Render a revision with `uvx --from chewcw-artefact@latest artefact format --kind intent --target issue --from-file <intent-file>`.' >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
printf '%s\n' 'Include that version in your report' >> "$tmp/skills/ship/finish-branch/SKILL.md"
printf '%s\n' 'Run `git diff --shortstat <base-branch>..<feature-branch>`.' >> "$tmp/skills/ship/finish-branch/SKILL.md"
printf '%s\n' 'Say: "Branch size: <files> files, <lines> changed lines."' >> "$tmp/skills/ship/finish-branch/SKILL.md"
printf '%s\n' 'Hand cleanup to the `branch-cleanup` skill.' >> "$tmp/skills/ship/finish-branch/SKILL.md"
printf '%s\n' 'Record the drift class as `drift_result`.' 'Run `uvx --from chewcw-artefact@latest artefact spec drift <spec-file>`.' 'Hand the reclaim to the `branch-cleanup` skill.' >> "$tmp/skills/ship/finish-branch/SKILL.md"
mkdir -p "$tmp/skills/ship/branch-cleanup/scripts"
printf '%s\n' '---' 'name: branch-cleanup' 'description: cleanup stub' '---' > "$tmp/skills/ship/branch-cleanup/SKILL.md"
printf '%s\n' \
  '`scripts/cleanup_worktree.py`' '`scripts/test_cleanup_worktree.py`' \
  '`--delete-branch`' '`--keep-worktree`' '`--branch`' \
  '`uncommitted branch content`' '`conflict outside the ai dirs`' \
  '`git worktree remove`' '`deleted (squashed as`' '`deleted (same tree as`' \
  '`8 | uncleared artefacts`' '`uncleared`' \
  >> "$tmp/skills/ship/branch-cleanup/SKILL.md"
printf '%s\n' 'Run `uvx --from chewcw-work-queue@latest work-queue wait --pr <n>`.' 'Run `uvx --from chewcw-work-queue@latest work-queue close --issue <n>`.' 'Revert. Triage cause. Do not clean up the branch.' >> "$tmp/skills/ship/branch-cleanup/SKILL.md"
cp "$here/../skills/ship/branch-cleanup/scripts/cleanup_worktree.py" "$tmp/skills/ship/branch-cleanup/scripts/cleanup_worktree.py"
cp "$here/../skills/ship/branch-cleanup/scripts/test_cleanup_worktree.py" "$tmp/skills/ship/branch-cleanup/scripts/test_cleanup_worktree.py"
for spec in ship/release knowledge/documentation-and-adrs plan/master-plan; do name=${spec##*/}; printf '%s\n' '---' "name: $name" "description: fake $name" '---' > "$tmp/skills/$spec/SKILL.md"; done
printf '%s\n' \
  'Render with `uvx --from chewcw-artefact@latest artefact format --kind release-notes --target file`.' \
  'Fallback, for a run with no tool. Headings: Rollback plan, What shipped, Observation window, Surprises.' \
  >> "$tmp/skills/ship/release/SKILL.md"
printf '%s\n' \
  'Render with `uvx --from chewcw-artefact@latest artefact format --kind adr --target file`.' \
  'Fallback, for a run with no tool. Headings: Status, Date, Context, Decision, Alternatives Considered, Consequences.' \
  >> "$tmp/skills/knowledge/documentation-and-adrs/SKILL.md"
printf '%s\n' \
  'Render with `uvx --from chewcw-artefact@latest artefact format --kind pack-index --target file`.' \
  'Fallback, for a run with no tool. Sections: Read this if you are, Decisions, Load-bearing assumptions, Vocabulary, Where things live.' \
  'More sections: Changed since the last seal, Hand this to an agent, Phases, Trace summary, Start here, What you owe back.' \
  'Fields: pack, title, status, version, date, requester, tech_lead, source_artifacts, questions_asked.' \
  'Lines: **Summary (30 seconds):**, **This pack is:**, **This pack is not:**.' \
  >> "$tmp/skills/plan/master-plan/SKILL.md"

# Connected-skill route fixtures: every required source present in this fake
# tree carries its route. project-roadmap is a stub target only. The markers
# copies satisfy the required script copies check for both skills.
mkdir -p "$tmp/skills/define/project-roadmap"
printf '%s\n' '---' 'name: project-roadmap' 'description: fake project-roadmap' '---' > "$tmp/skills/define/project-roadmap/SKILL.md"
mkdir -p "$tmp/skills/plan/pack-to-issues/scripts" "$tmp/skills/define/intent-to-scopes/scripts"
cp "$here/../skills/plan/pack-to-issues/scripts/markers.py" "$tmp/skills/plan/pack-to-issues/scripts/markers.py"
cp "$here/../skills/plan/pack-to-issues/scripts/markers.py" "$tmp/skills/define/intent-to-scopes/scripts/markers.py"
printf '%s\n' \
  '' \
  '## Next skill' \
  '' \
  '- `pack-to-issues` publishes this sealed pack to the tracker.' \
  '- If `pack-to-issues` is not installed, stop after sealing and say so.' \
  >> "$tmp/skills/plan/master-plan/SKILL.md"
printf '%s\n' \
  'The `master-plan` skill seals the pack. If the `master-plan` skill is not installed, stop. Do not publish from an unverified pack.' \
  >> "$tmp/skills/plan/pack-to-issues/SKILL.md"
for spec in define/grill-to-spec define/spec-from-issue define/spec-to-issue plan/writing-plans build/executing-plans build/subagent-driven-development; do
printf '%s\n' \
  '' \
  '## Next skill' \
  '' \
  '- If the pack or roadmap is wrong, name `pack@version` as `slug@version`, the `REL-` release, and the affected ids. Route a wrong pack to `master-plan` Phase 7. Route a wrong roadmap to `project-roadmap` Phase 7a.' \
  '- If the `master-plan` skill is not installed and the `project-roadmap` skill is not installed, record the finding in the current work artefact. Park it for the human through `capture` if installed, else stop and hand it over.' \
  >> "$tmp/skills/$spec/SKILL.md"
done
for spec in ship/ship ship/release ship/finish-branch ship/retrospective; do
printf '%s\n' \
  '' \
  '## Next skill' \
  '' \
  '- If a shipped release needs a roadmap record, `project-roadmap` Phase 7b records shipped dispositions. Phase 7a takes a proposal that needs a revision.' \
  '- If the `project-roadmap` skill is not installed, write the local record with roadmap, release, and pack_ref filled. Hand it to the human and stop.' \
  >> "$tmp/skills/$spec/SKILL.md"
done
printf '%s\n' \
  '' \
  '## Next skill' \
  '' \
  '- If the item needs a roadmap revision: `project-roadmap` Phase 7a owns the revision.' \
  '- If the `project-roadmap` skill is not installed, keep the item parked where it is.' \
  >> "$tmp/skills/intake/triage/SKILL.md"
printf '%s\n' \
  '' \
  '## Next skill' \
  '' \
  '- If the finding needs a roadmap revision: `project-roadmap` Phase 7a owns the revision.' \
  '- If the `project-roadmap` skill is not installed, keep the finding parked at `human:triage`.' \
  >> "$tmp/skills/intake/capture/SKILL.md"

cp -R "$tmp/skills" "$pristine/skills"
restore() { rm -rf "$tmp/skills"; cp -R "$pristine/skills" "$tmp/skills"; }
run_gate() { out=$(python3 "$tmp/scripts/validate_skills.py" "$@" 2>&1); code=$?; }

run_gate; check "clean tree passes" "$code" "0"
check_contains "clean tree reports all fake skills" "$out" "29 skills pass"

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

# Branch-cleanup loses its exit 8 row.
grep -v "8 | uncleared artefacts" "$pristine/skills/ship/branch-cleanup/SKILL.md" \
  > "$tmp/skills/ship/branch-cleanup/SKILL.md"
run_gate; check "missing branch-cleanup exit 8 contract fails the gate" "$code" "1"
check_contains "failure names the lost exit 8 contract" "$out" "8 | uncleared artefacts"
restore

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

# Hole 5d: writing-plans loses its scratch-probe delete rule.
grep -v "gh issue delete --yes" "$pristine/skills/plan/writing-plans/SKILL.md" \
  > "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "missing scratch-probe delete contract fails the gate" "$code" "1"
check_contains "failure names the lost scratch-probe token" "$out" "gh issue delete --yes"
restore

# Hole 5c: subagent-driven-development loses its saved-line contract.
grep -v "no which-plan ask" "$pristine/skills/build/subagent-driven-development/SKILL.md" \
  > "$tmp/skills/build/subagent-driven-development/SKILL.md"
run_gate; check "missing saved-line contract fails the gate" "$code" "1"
check_contains "failure names the lost saved-line contract" "$out" "no which-plan ask"
restore

# Comment test contract: the implementer prompt loses its comment-test line.
grep -v "unless an exception covers it" "$pristine/skills/build/subagent-driven-development/implementer-prompt.md" \
  > "$tmp/skills/build/subagent-driven-development/implementer-prompt.md"
run_gate; check "missing comment-test contract fails the gate" "$code" "1"
check_contains "failure reports a lost contract token" "$out" "behaviour contract lost"
restore

# Executing-plans loses its comment-test contract.
grep -v "unless an exception covers it" "$pristine/skills/build/executing-plans/SKILL.md" \
  > "$tmp/skills/build/executing-plans/SKILL.md"
run_gate; check "missing executing comment-test contract fails the gate" "$code" "1"
check_contains "failure reports a lost contract token" "$out" "behaviour contract lost"
restore

# Task reviewer contract: the reviewer prompt loses its comment check.
grep -v "kept under a named exception" "$pristine/skills/build/subagent-driven-development/task-reviewer-prompt.md" \
  > "$tmp/skills/build/subagent-driven-development/task-reviewer-prompt.md"
run_gate; check "missing reviewer comment contract fails the gate" "$code" "1"
check_contains "failure reports a lost contract token" "$out" "behaviour contract lost"
restore

# Completion contract: verify-completion loses its scan disposition line.
grep -v "undisposed hit blocks" "$pristine/skills/review/verify-completion/SKILL.md" \
  > "$tmp/skills/review/verify-completion/SKILL.md"
run_gate; check "missing completion scan contract fails the gate" "$code" "1"
check_contains "failure reports a lost contract token" "$out" "behaviour contract lost"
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
reset_gate
restore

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

# The timeout guard: dropping a timeout token must fail the gate.
echo "timeout guard"
reset_gate
restore
drop_needle build/subagent-driven-development/implementer-prompt.md "names the timeout value for this task"
run_gate; check "a lost timeout-value needle exits 1" "$code" "1"
check_contains "the refusal names the prompt file" "$out" "implementer-prompt.md"
check_contains "the refusal names the timeout token" "$out" "names the timeout value for this task"
reset_gate
restore
drop_needle build/subagent-driven-development/implementer-prompt.md "Never report the full suite green after a timeout"
run_gate; check "a lost timeout-stop needle exits 1" "$code" "1"
check_contains "the refusal names the stop token" "$out" "Never report the full suite green after a timeout"
reset_gate
restore
drop_needle build/test-driven-development/SKILL.md "report the blocked command and stop"
run_gate; check "a lost TDD timeout needle exits 1" "$code" "1"
check_contains "the refusal names the TDD file" "$out" "test-driven-development/SKILL.md"
reset_gate
restore
drop_needle build/executing-plans/SKILL.md "report the blocked command and stop"
run_gate; check "a lost executing-plans timeout needle exits 1" "$code" "1"
check_contains "the refusal names the executing-plans file" "$out" "executing-plans/SKILL.md"
reset_gate
restore

# The no-link rule: a rewrite that puts the link back must fail the gate.
echo "no .ai link"
reset_gate
restore
drop_needle build/git-worktrees/SKILL.md "No link to them is created"
run_gate; check "a lost no-link needle exits 1" "$code" "1"
check_contains "the refusal names the worktree skill" "$out" "git-worktrees/SKILL.md"

# Message and URL contract needles fail when lost.
echo "message and URL contracts"
reset_gate
for pair in \
  "intake/triage/SKILL.md|uvx --from chewcw-work-queue@latest work-queue url --issue <n>" \
  "define/spec-from-issue/SKILL.md|uvx --from chewcw-work-queue@latest work-queue url --issue <n>" \
  "define/spec-to-issue/SKILL.md|uvx --from chewcw-work-queue@latest work-queue url --issue <n>" \
  'define/spec-to-issue/SKILL.md|`work_queue_version` from `uvx --from chewcw-work-queue@latest work-queue --version`' \
  'define/spec-from-issue/SKILL.md|`work_queue_version` from `uvx --from chewcw-work-queue@latest work-queue --version`' \
  'intake/triage/SKILL.md|`work_queue_version` from `uvx --from chewcw-work-queue@latest work-queue --version`' \
  "intake/capture/SKILL.md|include that version in your report" \
  "review/code-review/SKILL.md|include that version in your report" \
  "review/security-review/SKILL.md|include that version in your report" \
  "define/grill-to-spec/SKILL.md|include that version in your report" \
  "define/intent-to-scopes/SKILL.md|include that version in your report" \
  "ship/finish-branch/SKILL.md|Include that version in your report" \
  "ship/finish-branch/SKILL.md|git diff --shortstat <base-branch>..<feature-branch>" \
  "ship/finish-branch/SKILL.md|Branch size:" \
  "ship/ship/SKILL.md|branch_size"; do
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

echo "ship pr-format contract"
reset_gate
restore
drop_needle ship/ship/SKILL.md "references/pr-format.md"
run_gate; check "missing ship pr-format pointer fails the gate" "$code" "1"
check_contains "the refusal names the lost pointer" "$out" "references/pr-format.md"
restore
drop_needle ship/ship/references/pr-format.md "## Spec and plan"
run_gate; check "missing pr-format heading fails the gate" "$code" "1"
check_contains "the refusal names the lost heading" "$out" "## Spec and plan"
restore
run_gate; check "restored ship pr-format fixtures pass" "$code" "0"

echo "ship release contract"
reset_gate
for needle in "scripts/verify_release.py" "scripts/test_verify_release.py" "references/release-contract.md" "tag_prefix" "version_file_pattern" "release_command" "UNKNOWN"; do
  restore
  drop_needle ship/ship/SKILL.md "$needle"
  run_gate
  check "missing release needle fails the gate: $needle" "$code" "1"
  check_contains "the refusal names the lost release needle: $needle" "$out" "$needle"
done
reset_gate
restore
run_gate; check "restored ship release fixtures pass" "$code" "0"

echo "branch cleanup contracts"
reset_gate
for pair in \
  "ship/branch-cleanup/SKILL.md|scripts/cleanup_worktree.py" \
  "ship/branch-cleanup/SKILL.md|scripts/test_cleanup_worktree.py" \
  "ship/branch-cleanup/SKILL.md|--delete-branch" \
  "ship/branch-cleanup/SKILL.md|--keep-worktree" \
  "ship/branch-cleanup/SKILL.md|--branch" \
  "ship/branch-cleanup/SKILL.md|uncommitted branch content" \
  "ship/branch-cleanup/SKILL.md|conflict outside the ai dirs" \
  "ship/branch-cleanup/SKILL.md|git worktree remove" \
  "ship/branch-cleanup/SKILL.md|deleted (squashed as" \
  "ship/branch-cleanup/SKILL.md|deleted (same tree as"; do
  file=${pair%%|*}
  needle=${pair#*|}
  restore
  drop_needle "$file" "$needle"
  run_gate
  check "missing cleanup needle fails the gate: $needle" "$code" "1"
  check_contains "failure names the lost cleanup needle: $needle" "$out" "$needle"
done
reset_gate
restore

echo "ship ownership contracts"
reset_gate
for pair in \
  "ship/finish-branch/SKILL.md|drift_result" \
  "ship/finish-branch/SKILL.md|artefact spec drift" \
  "ship/ship/SKILL.md|drift_result" \
  "ship/ship/SKILL.md|merge_strategy" \
  "ship/branch-cleanup/SKILL.md|work-queue wait --pr" \
  "ship/branch-cleanup/SKILL.md|work-queue close" \
  "ship/branch-cleanup/SKILL.md|Revert. Triage cause. Do not clean up the branch."; do
  file=${pair%%|*}
  needle=${pair#*|}
  restore
  drop_needle "$file" "$needle"
  run_gate
  check "missing owner needle fails the gate: $needle" "$code" "1"
  check_contains "failure names the lost owner needle: $needle" "$out" "$needle"
done
reset_gate
restore
run_gate; check "restored ownership fixtures pass" "$code" "0"
echo "ship ownership forbidden tokens"
reset_gate
for pair in \
  "ship/finish-branch/SKILL.md|cleanup_worktree.py" \
  "ship/finish-branch/SKILL.md|--keep-worktree" \
  "ship/finish-branch/SKILL.md|--delete-branch" \
  "ship/finish-branch/SKILL.md|work-queue close" \
  "ship/finish-branch/SKILL.md|Step 6" \
  "ship/ship/SKILL.md|cleanup_worktree.py" \
  "ship/ship/SKILL.md|--delete-branch" \
  "ship/ship/SKILL.md|work-queue close" \
  "ship/ship/SKILL.md|artefact spec drift" \
  "ship/ship/SKILL.md|git diff --shortstat <base-branch>..HEAD"; do
  file=${pair%%|*}
  needle=${pair#*|}
  restore
  printf '%s\n' "Injected $needle" >> "$tmp/skills/$file"
  run_gate
  check "forbidden token fails the gate: $needle" "$code" "1"
  check_contains "failure names the forbidden token: $needle" "$out" "$needle"
done
reset_gate
restore
run_gate; check "restored forbidden fixtures pass" "$code" "0"

echo "intent-to-scopes front door contracts"
reset_gate
for pair in \
  "define/intent-to-scopes/SKILL.md|name the source shape" \
  "define/intent-to-scopes/SKILL.md|FIT VERDICT:" \
  "define/intent-to-scopes/SKILL.md|three counts" \
  "define/intent-to-scopes/SKILL.md|skips the interview" \
  "define/intent-to-scopes/SKILL.md|only for a vague input with no source doc" \
  "define/intent-to-scopes/SKILL.md|already split epic"; do
  file=${pair%%|*}; needle=${pair#*|}
  restore
  drop_needle "$file" "$needle"
  run_gate
  check "missing front door needle fails the gate: $needle" "$code" "1"
  check_contains "failure names the lost front door needle: $needle" "$out" "$needle"
done
reset_gate
restore
run_gate; check "restored front door fixtures pass" "$code" "0"

echo "intent-to-scopes split and publish contracts"
reset_gate
for pair in \
  "define/intent-to-scopes/SKILL.md|Count is a result, not a quota" \
  "define/intent-to-scopes/SKILL.md|Create one parent with \`kind:epic\` and no queue label" \
  "define/intent-to-scopes/SKILL.md|one verdict per piece" \
  "define/intent-to-scopes/SKILL.md|source record on the parent" \
  "define/intent-to-scopes/SKILL.md|bounded today"; do
  file=${pair%%|*}; needle=${pair#*|}
  restore
  drop_needle "$file" "$needle"
  run_gate
  check "missing split needle fails the gate: $needle" "$code" "1"
  check_contains "failure names the lost split needle: $needle" "$out" "$needle"
done
reset_gate
restore
run_gate; check "restored split fixtures pass" "$code" "0"

echo "intent-to-scopes live failure contracts"
reset_gate
for pair in \
  "define/intent-to-scopes/SKILL.md|fit verdict at intake" \
  "define/intent-to-scopes/SKILL.md|named tool is a plan decision" \
  "define/intent-to-scopes/SKILL.md|Delegation is not an answer" \
  "define/intent-to-scopes/SKILL.md|report carries this took line"; do
  file=${pair%%|*}; needle=${pair#*|}
  restore
  drop_needle "$file" "$needle"
  run_gate
  check "missing live failure needle fails the gate: $needle" "$code" "1"
  check_contains "failure names the lost live failure needle: $needle" "$out" "$needle"
done
reset_gate
restore
run_gate; check "restored live failure fixtures pass" "$code" "0"

echo "intent revision render contracts"
reset_gate
restore
drop_needle define/intent-to-scopes/SKILL.md "artefact format --kind intent --target issue --from-file <intent-file>"
run_gate; check "a lost revision render needle exits 1" "$code" "1"
check_contains "the refusal names the lost render token" "$out" "--from-file <intent-file>"
restore
printf '%s\n' "Injected the whole intent file, verbatim, frontmatter included" >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
run_gate; check "a manual assembly token exits 1" "$code" "1"
check_contains "the refusal names the forbidden token" "$out" "frontmatter included"
restore
printf '%s\n' "## Intent revision <N>" >> "$tmp/skills/define/intent-to-scopes/SKILL.md"
run_gate; check "a revision heading token exits 1" "$code" "1"
check_contains "the refusal names the heading token" "$out" "Intent revision"
restore
run_gate; check "restored revision render fixtures pass" "$code" "0"

# Format command contracts: a lost render command needle fails the gate.
echo "format command contracts"
reset_gate
for pair in \
  "build/test-driven-development/SKILL.md|uvx --from chewcw-artefact@latest artefact format --kind inline --target file" \
  "build/test-driven-development/SKILL.md|uvx --from chewcw-artefact@latest artefact format --kind gate --target issue" \
  "build/test-driven-development/references/entry-gate.md|uvx --from chewcw-artefact@latest artefact format --kind gate --target issue" \
  "build/test-driven-development/references/entry-gate.md|uvx --from chewcw-artefact@latest artefact format --kind inbox --target file --body-only" \
  "ship/demo-evidence/SKILL.md|uvx --from chewcw-artefact@latest artefact format --kind evidence-summary --target file" \
  "ship/release/SKILL.md|uvx --from chewcw-artefact@latest artefact format --kind release-notes --target file" \
  "knowledge/documentation-and-adrs/SKILL.md|uvx --from chewcw-artefact@latest artefact format --kind adr --target file" \
  "plan/master-plan/SKILL.md|uvx --from chewcw-artefact@latest artefact format --kind pack-index --target file" \
  "define/intent-to-scopes/SKILL.md|uvx --from chewcw-artefact@latest artefact format --kind intent --target file" \
  "define/intent-to-scopes/SKILL.md|uvx --from chewcw-artefact@latest artefact format --kind slice --target issue"; do
  file=${pair%%|*}
  needle=${pair#*|}
  restore
  drop_needle "$file" "$needle"
  run_gate
  check "missing format needle fails the gate: $needle" "$code" "1"
  check_contains "failure names the lost format needle: $needle" "$out" "$needle"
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

echo "required cleanup script copies"
reset_gate
restore
run_gate; check "present required cleanup copies pass" "$code" "0"
rm "$tmp/skills/ship/branch-cleanup/scripts/cleanup_worktree.py"
run_gate; check "a missing required cleanup script exits 1" "$code" "1"
check_contains "the missing refusal names the script" "$out" "required script copy missing: skills/ship/branch-cleanup/scripts/cleanup_worktree.py"
restore
rm "$tmp/skills/ship/branch-cleanup/scripts/test_cleanup_worktree.py"
run_gate; check "a missing required cleanup test exits 1" "$code" "1"
check_contains "the missing refusal names the test copy" "$out" "required script copy missing: skills/ship/branch-cleanup/scripts/test_cleanup_worktree.py"
restore
run_gate; check "restored required cleanup copies pass" "$code" "0"

# The link parent guard: a rewrite that drops a link step must fail the gate.
echo "link parent guard"
reset_gate
restore
drop_needle define/intent-to-scopes/SKILL.md "as a child of the epic"
run_gate; check "a lost epic link needle exits 1" "$code" "1"
check_contains "the refusal names the define skill" "$out" "intent-to-scopes/SKILL.md"
reset_gate
restore
drop_needle define/intent-to-scopes/SKILL.md "work-queue link --issue <blocked> --blocked-by <blocker>"
run_gate; check "a lost blocked-by link needle exits 1" "$code" "1"
check_contains "the refusal names the define skill blocked-by needle" "$out" "intent-to-scopes/SKILL.md"
reset_gate
restore
drop_needle plan/pack-to-issues/SKILL.md "as a child of the epic"
run_gate; check "a lost pack-to-issues epic link needle exits 1" "$code" "1"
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
drop_needle review/no-comments/SKILL.md "no subagent can be dispatched"
run_gate; check "a lost no-comments fallback needle exits 1" "$code" "1"
check_contains "the refusal names the no-comments skill" "$out" "review/no-comments/SKILL.md"
check_contains "the refusal names the fallback token" "$out" "no subagent can be dispatched"
reset_gate
restore
run_gate; check "restored tree passes after the no-comments fallback case" "$code" "0"
drop_needle ship/retrospective/SKILL.md "child of the retro parent"
run_gate; check "a lost retro link needle exits 1" "$code" "1"
check_contains "the refusal names the retro skill" "$out" "ship/retrospective/SKILL.md"

# The out-of-scope routing guard: a rewrite that drops a routing line must fail the gate.
echo "out-of-scope routing guard"
reset_gate
restore
drop_needle define/grill-to-spec/references/gate.md "record-out-of-scope --spec <spec-file>"
run_gate; check "a lost grill gate writer needle exits 1" "$code" "1"
check_contains "the refusal names the grill gate file" "$out" "define/grill-to-spec/references/gate.md"
reset_gate
restore
drop_needle define/spec-from-issue/references/gate.md "record-out-of-scope --spec <spec-file>"
run_gate; check "a lost spec-from-issue gate writer needle exits 1" "$code" "1"
check_contains "the refusal names the spec-from-issue gate file" "$out" "define/spec-from-issue/references/gate.md"
reset_gate
restore
drop_needle define/spec-to-issue/SKILL.md "record-out-of-scope --spec <file>"
run_gate; check "a lost spec-to-issue routing needle exits 1" "$code" "1"
check_contains "the refusal names the spec-to-issue skill" "$out" "define/spec-to-issue/SKILL.md"
reset_gate
restore
drop_needle plan/writing-plans/SKILL.md "lands in neither as planned work"
run_gate; check "a lost writing-plans exclusion needle exits 1" "$code" "1"
check_contains "the refusal names the writing-plans skill" "$out" "plan/writing-plans/SKILL.md"
reset_gate
restore
run_gate; check "restored tree passes after the routing cases" "$code" "0"

# Success Criteria prose: a lost criteria needle must fail the gate.
echo "success criteria contract"
reset_gate
restore
drop_needle plan/writing-plans/SKILL.md "**Acceptance:**"
run_gate; check "a lost Acceptance needle exits 1" "$code" "1"
check_contains "the refusal names the writing-plans skill" "$out" "plan/writing-plans/SKILL.md"
check_contains "the refusal names the Acceptance token" "$out" "**Acceptance:**"
reset_gate
restore
run_gate; check "restored tree passes after the Acceptance case" "$code" "0"
drop_needle plan/writing-plans/SKILL.md "criterion no task cites"
run_gate; check "a lost criterion-citation needle exits 1" "$code" "1"
check_contains "the refusal names the writing-plans skill again" "$out" "plan/writing-plans/SKILL.md"
check_contains "the refusal names the criterion token" "$out" "criterion no task cites"
reset_gate
restore
run_gate; check "restored tree passes after the criterion-citation case" "$code" "0"
drop_needle define/spec-to-issue/SKILL.md 'no `## Success Criteria` heading'
run_gate; check "a lost spec-to-issue heading needle exits 1" "$code" "1"
check_contains "the refusal names the spec-to-issue skill" "$out" "define/spec-to-issue/SKILL.md"
check_contains "the refusal names the heading token" "$out" 'no `## Success Criteria` heading'
reset_gate
restore
run_gate; check "restored tree passes after the spec-to-issue heading case" "$code" "0"
drop_needle define/grill-to-spec/references/gate.md "Every functional claim carries a Success Criteria bullet"
run_gate; check "a lost grill gate criteria needle exits 1" "$code" "1"
check_contains "the refusal names the grill gate file" "$out" "define/grill-to-spec/references/gate.md"
check_contains "the refusal names the grill criteria token" "$out" "Every functional claim carries a Success Criteria bullet"
reset_gate
restore
run_gate; check "restored tree passes after the grill gate case" "$code" "0"
drop_needle define/spec-from-issue/references/gate.md "Every functional claim carries a Success Criteria bullet"
run_gate; check "a lost spec-from-issue gate criteria needle exits 1" "$code" "1"
check_contains "the refusal names the spec-from-issue gate file" "$out" "define/spec-from-issue/references/gate.md"
check_contains "the refusal names the spec-from-issue criteria token" "$out" "Every functional claim carries a Success Criteria bullet"
reset_gate
restore
run_gate; check "restored tree passes after the spec-from-issue gate case" "$code" "0"
drop_needle define/grill-to-spec/references/gate.md "Every item bullet in User Stories"
run_gate; check "a lost grill item ID needle exits 1" "$code" "1"
check_contains "the refusal names the grill gate file" "$out" "define/grill-to-spec/references/gate.md"
check_contains "the refusal names the grill item token" "$out" "Every item bullet in User Stories"
reset_gate
restore
run_gate; check "restored tree passes after the grill item case" "$code" "0"
drop_needle define/spec-from-issue/references/gate.md "Every item bullet in User Stories"
run_gate; check "a lost spec-from-issue item ID needle exits 1" "$code" "1"
check_contains "the refusal names the spec-from-issue gate file" "$out" "define/spec-from-issue/references/gate.md"
check_contains "the refusal names the spec-from-issue item token" "$out" "Every item bullet in User Stories"
reset_gate
restore
run_gate; check "restored tree passes after the spec-from-issue item case" "$code" "0"
drop_needle define/grill-to-spec/references/spec-format.md "Only item sections carry IDs"
run_gate; check "a lost grill spec-format item IDs needle exits 1" "$code" "1"
check_contains "the refusal names the grill spec-format file" "$out" "define/grill-to-spec/references/spec-format.md"
check_contains "the refusal names the item IDs token" "$out" "Only item sections carry IDs"
reset_gate
restore
run_gate; check "restored tree passes after the grill spec-format item IDs case" "$code" "0"
drop_needle define/grill-to-spec/references/spec-format.md "- US-<n>: As an <actor>"
run_gate; check "a lost grill spec-format US shape needle exits 1" "$code" "1"
check_contains "the refusal names the US shape token" "$out" "- US-<n>: As an <actor>"
reset_gate
restore
run_gate; check "restored tree passes after the grill spec-format US case" "$code" "0"
drop_needle define/grill-to-spec/references/spec-format.md "- DEC-<n>: <decision in one line>"
run_gate; check "a lost grill spec-format DEC shape needle exits 1" "$code" "1"
check_contains "the refusal names the DEC shape token" "$out" "- DEC-<n>: <decision in one line>"
reset_gate
restore
run_gate; check "restored tree passes after the grill spec-format DEC case" "$code" "0"
drop_needle define/grill-to-spec/references/spec-format.md "- SM-<n>: <seam in one line>"
run_gate; check "a lost grill spec-format SM shape needle exits 1" "$code" "1"
check_contains "the refusal names the SM shape token" "$out" "- SM-<n>: <seam in one line>"
reset_gate
restore
run_gate; check "restored tree passes after the grill spec-format SM case" "$code" "0"
drop_needle define/grill-to-spec/references/spec-format.md "- TD-<n>: <testing decision in one line>"
run_gate; check "a lost grill spec-format TD shape needle exits 1" "$code" "1"
check_contains "the refusal names the TD shape token" "$out" "- TD-<n>: <testing decision in one line>"
reset_gate
restore
run_gate; check "restored tree passes after the grill spec-format TD case" "$code" "0"
drop_needle define/grill-to-spec/references/spec-format.md "Every bullet carries an OOS ID first"
run_gate; check "a lost grill spec-format OOS form needle exits 1" "$code" "1"
check_contains "the refusal names the OOS form token" "$out" "Every bullet carries an OOS ID first"
reset_gate
restore
run_gate; check "restored tree passes after the grill spec-format OOS form case" "$code" "0"
drop_needle define/grill-to-spec/references/spec-format.md "- OOS-1: Nothing is excluded."
run_gate; check "a lost grill spec-format OOS nothing needle exits 1" "$code" "1"
check_contains "the refusal names the OOS nothing token" "$out" "- OOS-1: Nothing is excluded."
reset_gate
restore
run_gate; check "restored tree passes after the grill spec-format OOS nothing case" "$code" "0"
drop_needle review/verify-completion/SKILL.md "proof run --spec <spec-file>"
run_gate; check "a lost verify-completion proof needle exits 1" "$code" "1"
check_contains "the refusal names the verify-completion skill" "$out" "review/verify-completion/SKILL.md"
check_contains "the refusal names the proof run token" "$out" "proof run --spec <spec-file>"
reset_gate
restore
run_gate; check "restored tree passes after the verify-completion proof case" "$code" "0"
drop_needle ship/ship/SKILL.md "proof require --plan <plan-dir> --spec <spec-file>"
run_gate; check "a lost ship proof needle exits 1" "$code" "1"
check_contains "the refusal names the ship skill" "$out" "ship/ship/SKILL.md"
check_contains "the refusal names the proof require token" "$out" "proof require --plan <plan-dir> --spec <spec-file>"
reset_gate
restore
run_gate; check "restored tree passes after the ship proof case" "$code" "0"
drop_needle ship/ship/references/pr-format.md "One line per criterion"
run_gate; check "a lost pr-format criterion needle exits 1" "$code" "1"
check_contains "the refusal names the pr-format file" "$out" "ship/ship/references/pr-format.md"
check_contains "the refusal names the pr-format token" "$out" "One line per criterion"
reset_gate
restore
run_gate; check "restored tree passes after the pr-format case" "$code" "0"
drop_needle plan/writing-plans/SKILL.md "**Derived criteria:**"
run_gate; check "a lost Derived criteria needle exits 1" "$code" "1"
check_contains "the refusal names the writing-plans skill" "$out" "plan/writing-plans/SKILL.md"
reset_gate
restore
drop_needle build/test-plan/SKILL.md "no derived-criteria line"
run_gate; check "a lost derived-criteria source needle exits 1" "$code" "1"
check_contains "the refusal names the test-plan skill" "$out" "build/test-plan/SKILL.md"
reset_gate
restore
run_gate; check "restored tree passes after the derived cases" "$code" "0"

# Architect and arena closing-command needles fail when lost.
echo "architect and arena closing commands"
reset_gate
restore
drop_needle plan/architect/SKILL.md "ai-path brainstorm"
run_gate; check "a lost architect brainstorm needle exits 1" "$code" "1"
check_contains "the refusal names the architect skill" "$out" "plan/architect/SKILL.md"
check_contains "the refusal names the lost token" "$out" "ai-path brainstorm"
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

drop_exact_line() { # $1 file under the temp repo, $2 exact line content to delete
  python3 - "$tmp/skills/$1" "$2" <<'NOPY'
import sys
from pathlib import Path
p = Path(sys.argv[1])
needle = sys.argv[2]
p.write_text("".join(l for l in p.read_text().splitlines(keepends=True) if l.strip() != needle))
NOPY
}

echo "message contract guard"
for pair in \
  "plan/architect/SKILL.md|architect-close" "plan/arena/SKILL.md|arena-close" \
  "build/executing-plans/SKILL.md|executing-plans-isolation" "build/executing-plans/SKILL.md|executing-plans-isolation-protected" "build/executing-plans/SKILL.md|executing-plans-isolated-line" \
  "build/git-worktrees/SKILL.md|git-worktrees-workspace-on-branch" "build/git-worktrees/SKILL.md|git-worktrees-workspace-detached" \
  "build/test-driven-development/SKILL.md|test-driven-development-entry-gate" "build/test-driven-development/SKILL.md|test-driven-development-gate-receipt" "build/test-driven-development/references/entry-gate.md|test-driven-development-entry-gate" "build/test-driven-development/references/entry-gate.md|test-driven-development-gate-receipt" \
  "define/grill-to-spec/SKILL.md|grill-to-spec-design-question" "define/grill-to-spec/SKILL.md|grill-to-spec-spec-gate" "define/grill-to-spec/SKILL.md|grill-to-spec-design-closed" \
  "define/intent-to-scopes/SKILL.md|intent-to-scopes-design-question" "define/intent-to-scopes/SKILL.md|intent-to-scopes-slice-set" "define/intent-to-scopes/SKILL.md|intent-to-scopes-publish-report" \
  "define/spec-from-issue/SKILL.md|spec-from-issue-report" "define/spec-from-issue/SKILL.md|spec-from-issue-park-question" "define/spec-to-issue/SKILL.md|spec-to-issue-report" "intake/capture/SKILL.md|capture-issue-body" \
  "intake/triage/SKILL.md|triage-brief" "intake/triage/SKILL.md|triage-issue-body" "intake/triage/SKILL.md|triage-marker-comment" "intake/triage/SKILL.md|triage-report" \
  "intake/triage/references/routes.md|triage-question-body" "intake/triage/references/routes.md|triage-needs-info" "intake/triage/references/routes.md|triage-marker-comment" "intake/triage/references/routes.md|triage-close-comment" \
  "review/code-review/references/review-playbook.md|code-review-finding" "review/dual-blind-review/SKILL.md|dual-blind-review-judge-report" "review/dual-blind-review/SKILL.md|dual-blind-review-verdict" \
  "review/security-review/SKILL.md|security-review-threat-model" "review/security-review/SKILL.md|security-review-finding" "review/verify-completion/SKILL.md|verify-completion-report" \
  "ship/demo-evidence/SKILL.md|demo-evidence-report" \
  "ship/finish-branch/SKILL.md|finish-branch-tests-failing" "ship/finish-branch/SKILL.md|finish-branch-discard" "ship/finish-branch/SKILL.md|finish-branch-keep" "ship/finish-branch/SKILL.md|finish-branch-summary" \
  "ship/finish-branch/SKILL.md|skill-msg chain start" "ship/finish-branch/SKILL.md|skill-msg chain answer" "ship/finish-branch/SKILL.md|skill-msg chain next" \
  "ship/ship/SKILL.md|pr-body"; do
  file=${pair%%|*}; tpl=${pair#*|}
  case "$tpl" in
    "skill-msg chain "*) needle=$tpl ;;
    *) needle="skill-msg render $tpl" ;;
  esac
  restore
  drop_exact_line "$file" "$needle"
  run_gate
  check "missing message call fails: $file $tpl" "$code" "1"
  check_contains "failure names lost call: $tpl" "$out" "$needle"
done
restore
drop_needle plan/architect/SKILL.md "If that run fails, stop and report"
run_gate; check "missing failure sentence fails the gate" "$code" "1"
check_contains "failure names failure sentence" "$out" "failure sentence"
restore
printf 'skill-msg question --id Q4a\n' >> "$tmp/skills/ship/finish-branch/SKILL.md"
run_gate; check "removed question command fails the gate" "$code" "1"
check_contains "failure names removed question" "$out" "skill-msg question"
restore
printf 'skill-msg report\n' >> "$tmp/skills/plan/architect/SKILL.md"
run_gate; check "removed report command fails the gate" "$code" "1"
check_contains "failure names removed report" "$out" "skill-msg report"
reset_gate
restore
run_gate; check "restored tree passes after message contract cases" "$code" "0"

# Chain map template and path needles fail when lost.
echo "chain map contracts"
for pair in \
  "ship/finish-branch/SKILL.md|<skill-directory>/assets/chain-q4.json" \
  "ship/finish-branch/SKILL.md|<skill-directory>/assets/chain-q4-detached.json"; do
  file=${pair%%|*}; needle=${pair#*|}
  restore
  drop_needle "$file" "$needle"
  run_gate
  check "missing chain map path fails: $needle" "$code" "1"
  check_contains "failure names lost chain map path: $needle" "$out" "$needle"
done
for pair in \
  'ship/finish-branch/assets/chain-q4.json|"finish-branch-q4"' \
  'ship/finish-branch/assets/chain-q4-detached.json|"finish-branch-q4-detached"'; do
  file=${pair%%|*}; needle=${pair#*|}
  restore
  drop_needle "$file" "$needle"
  run_gate
  check "missing chain map template fails: $needle" "$code" "1"
  check_contains "failure names lost chain map template: $needle" "$out" "$needle"
done
restore
run_gate; check "restored tree passes after chain map cases" "$code" "0"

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
grep -v "triage: route=human:approve" "$pristine/skills/define/spec-to-issue/SKILL.md" \
  > "$tmp/cut"; cp "$tmp/cut" "$tmp/skills/define/spec-to-issue/SKILL.md"
run_gate; check "a lost marker line exits 1" "$code" "1"
check_contains "the refusal names the lost behaviour contract" "$out" "behaviour contract lost"
check_contains "the refusal names the marker line" "$out" "triage: route=human:approve"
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

Status lives in `$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)/progress.md`.
Record status there, never in this plan directory.
Never write execution state into the plan directory.
Plan commands: `artefact plan create`, `artefact plan check`, `artefact plan seal`.
Render with `artefact format --kind plan-index --target file`, same form for `plan-task`.
Fallback sections in order: Global Constraints, Conventions. Fields: issue, stage.
Fallback task blocks: **Depends on:**, **Files:**, **Interfaces:**, **Non-goals:**.
Root form: `cd "$(git rev-parse --show-toplevel)"`. Never an absolute checkout path.
MD
run_gate; check "a mutated fallback heading exits 1" "$code" "1"
check_contains "the refusal names the missing heading" "$out" "fallback missing heading"
restore
# skip case: format needle present but no fallback prose is skipped by design.
grep -v "Fallback" "$pristine/skills/plan/writing-plans/SKILL.md" \
  > "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "a format kind with no fallback prose is skipped" "$code" "0"
restore

# full template fence: spec-format.md contains a fenced template with 4+ kind headings
cat > "$tmp/skills/define/spec-from-issue/references/spec-format.md" <<'MD'
# The spec format

Fallback list, for a run with no tool: topic, status, gate, repo, issue, revision, base, touches.
Fallback section list, in order: Intent, Problem Statement, Solution, User Stories, Success Criteria, Implementation Decisions, Seams, Testing Decisions, Out of Scope, Further Notes, Revisions.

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
Render with `uvx --from chewcw-artefact@latest artefact format --kind spec --target file`.
include that version in your report
MD
add_msg define/grill-to-spec grill-to-spec-design-question grill-to-spec-spec-gate grill-to-spec-design-closed
printf '%s\n' \
  '' \
  '## Next skill' \
  '' \
  '- If the pack or roadmap is wrong, name `pack@version` as `slug@version`, the `REL-` release, and the affected ids. Route a wrong pack to `master-plan` Phase 7. Route a wrong roadmap to `project-roadmap` Phase 7a.' \
  '- If the `master-plan` skill is not installed and the `project-roadmap` skill is not installed, record the finding in the current work artefact. Park it for the human through `capture` if installed, else stop and hand it over.' \
  >> "$tmp/skills/define/grill-to-spec/SKILL.md"
for s in define/grill-to-spec define/spec-from-issue define/spec-to-issue; do
  cat > "$tmp/skills/$s/references/spec-format.md" <<MD
<!-- provenance for $s -->

# The spec format

Wrong header for $s.

## Shared

Fallback list, for a run with no tool: topic, status, gate, repo, issue, revision, base, touches.
Fallback section list, in order: Intent, Problem Statement, Solution, User Stories, Success Criteria, Implementation Decisions, Seams, Testing Decisions, Out of Scope, Further Notes, Revisions.
Only item sections carry IDs.
- US-<n>: As an <actor>
- DEC-<n>: <decision in one line>
- SM-<n>: <seam in one line>
- TD-<n>: <testing decision in one line>
Every bullet carries an OOS ID first.
- OOS-1: Nothing is excluded.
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

echo "master-plan identity phrase audit"
cp "$tmp/skills/plan/master-plan/SKILL.md" "$tmp/master-plan-skill.bak"
printf '%s\n' 'The receiving team sizes the work.' >> "$tmp/skills/plan/master-plan/SKILL.md"
run_gate; check "banned identity phrase fails the gate" "$code" "1"
check_contains "failure names the banned phrase rule" "$out" "banned identity phrase"
check_contains "failure names the phrase text" "$out" "receiving team"
cp "$tmp/master-plan-skill.bak" "$tmp/skills/plan/master-plan/SKILL.md"
printf 'The receiving\nteam sizes the work.\n' >> "$tmp/skills/plan/master-plan/SKILL.md"
run_gate; check "banned identity phrase split across lines fails the gate" "$code" "1"
check_contains "the wrapped failure names the banned phrase rule" "$out" "banned identity phrase"
cp "$tmp/master-plan-skill.bak" "$tmp/skills/plan/master-plan/SKILL.md"
run_gate; check "restored master-plan passes after the identity case" "$code" "0"

# Connected-skill routing: a deleted route, a deleted fallback, and a
# nonexistent Next skill target each fail the gate naming the route.
echo "connected-skill routing"
grep -v "pack-to-issues" "$pristine/skills/plan/master-plan/SKILL.md" \
  > "$tmp/skills/plan/master-plan/SKILL.md"
run_gate; check "a deleted master-plan route fails the gate" "$code" "1"
check_contains "the refusal names the lost route source" "$out" "master-plan"
check_contains "the refusal names the lost route target" "$out" "pack-to-issues"
check_contains "the refusal names the route" "$out" "required route"
restore
grep -v "not installed" "$pristine/skills/plan/master-plan/SKILL.md" \
  > "$tmp/skills/plan/master-plan/SKILL.md"
run_gate; check "a deleted route fallback fails the gate" "$code" "1"
check_contains "the refusal names the fallback" "$out" "fallback"
check_contains "the refusal names the fallback route target" "$out" "pack-to-issues"
restore
grep -v "publishes this sealed pack" "$pristine/skills/plan/master-plan/SKILL.md" \
  > "$tmp/skills/plan/master-plan/SKILL.md"
printf '%s\n' '- `pack-to-issuez` publishes this sealed pack to the tracker.' \
  >> "$tmp/skills/plan/master-plan/SKILL.md"
run_gate; check "a nonexistent Next skill target fails the gate" "$code" "1"
check_contains "the refusal names the nonexistent target" "$out" "pack-to-issuez"
restore
grep -v "not installed" "$pristine/skills/plan/writing-plans/SKILL.md" \
  > "$tmp/skills/plan/writing-plans/SKILL.md"
printf '%s\n' '- If neither option is not installed, stop and hand it over.' \
  >> "$tmp/skills/plan/writing-plans/SKILL.md"
run_gate; check "a neither-only fallback naming no target fails the gate" "$code" "1"
check_contains "the refusal names the fallback" "$out" "fallback"
check_contains "the refusal names the fallback route target" "$out" "master-plan"
restore
printf '%s\n' '- `no-such-skill@v2` and `Imaginary-Skill` and `missing_skill` also publish this sealed pack.' \
  >> "$tmp/skills/plan/master-plan/SKILL.md"
run_gate; check "exotic Next skill tokens fail the gate" "$code" "1"
check_contains "the refusal names the versioned token" "$out" "no-such-skill"
check_contains "the refusal names the capitalised token" "$out" "imaginary-skill"
check_contains "the refusal names the underscored token" "$out" "missing-skill"
restore
run_gate; check "restored tree passes after the routing cases" "$code" "0"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
