#!/usr/bin/env bash
# dev-tools/skill-msg/tests/test.sh
set -uo pipefail
here=$(cd "$(dirname "$0")" && pwd)
sm="$here/../bin/skill-msg"
tpl="$here/../skill_msg/templates"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"; rm -f "$tpl/zz-test.md" "$tpl/zz-other.md"' EXIT
mkdir -p "$tpl"
pass=0 fail=0
ok() { pass=$((pass + 1)); printf '  ok   %s\n' "$1"; }
bad() { fail=$((fail + 1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check() { [ "$2" = "$3" ] && ok "$1" || bad "$1" "expected [$3] got [$2]"; }
contains() { case "$2" in *"$3"*) ok "$1" ;; *) bad "$1" "no '$3' in: $2" ;; esac; }
contains "publish report slices description shows blocked clause" "$(cat "$tpl/intent-to-scopes-publish-report.md")" "blocked by #"
contains "publish report slices description shows unblocked clause" "$(cat "$tpl/intent-to-scopes-publish-report.md")" "blocked by nothing"
out="" err="" code=0
run() { out=$("$sm" "$@" 2>"$tmp/err"); code=$?; err=$(cat "$tmp/err"); }

cat > "$tpl/zz-test.md" <<'TPL'
---
description: Test shape
values:
  title:
    description: Short title
  note:
    description: Optional note
    optional: true
  item:
    description: Repeated item
    list: true
  tag:
    description: Optional tag line
    optional: true
    list: true
---

## {{title}}
- note: {{note}}
{{item}}
{{tag}}
TPL

run --version
check "version prints" "$out" "3.1.0"
want="$out"
out=$(PYTHONPATH="$here/.." python3 -m skill_msg --version 2>"$tmp/err"); code=$?
check "module version exits 0" "$code" "0"
check "module version matches console" "$out" "$want"

run render zz-test --value title=Hello --value note=a=b --value item=--x --value item=second
want=$(cat <<'BLOCK'
## Hello
- note: a=b
--x
second
(empty)
BLOCK
)
check "scalar and list render exactly" "$out" "$want"

run render zz-test --value title=T --value item=x
want=$(cat <<'BLOCK'
## T
- note: (empty)
x
(empty)
BLOCK
)
check "optional scalar renders (empty)" "$out" "$want"

run render zz-test --value title=Line --value note=$'first\nsecond {{title}} ={{' --value item=x
contains "multiline value keeps newline" "$out" $'first\nsecond {{title}} ={{'
contains "inserted braces are not rendered" "$out" "{{title}}"

run render zz-test --value note=x --value item=y
check "missing required exits 1" "$code" "1"
contains "missing required names description" "$err" "Short title"

run render zz-test --value title=x --value item=y --value nope=z
check "unknown value exits 1" "$code" "1"
contains "unknown value describes valid values" "$err" "Optional note"

run render nope
check "unknown type exits 1" "$code" "1"
contains "unknown type names type" "$err" "nope"

run render zz-test --value title=A --value title=B --value item=x
check "duplicate scalar exits 1" "$code" "1"
contains "duplicate scalar names description" "$err" "Short title"

run render zz-test --value title= --value item=x
check "empty value exits 1" "$code" "1"
contains "empty value names description" "$err" "Short title"

run render zz-test --value title
check "malformed value exits 1" "$code" "1"
contains "malformed value names syntax" "$err" "name=value"

run render
check "missing type exits 2" "$code" "2"
contains "missing type prints one error line" "$err" "error:"

run nonsense
check "unknown command exits 2" "$code" "2"

# A newline-ended value on the last body line must not create a second
# trailing newline. Command substitution strips trailing newlines, so capture
# to a file and recover the exact bytes with an "x" sentinel.
"$sm" render zz-test --value title=T --value item=i --value tag=$'x\n' >"$tmp/nl" 2>"$tmp/nl-err"
nl_code=$?
if [ "$nl_code" -eq 0 ]; then ok "trailing-newline render exits 0"; else bad "trailing-newline render exits 0" "code $nl_code: $(cat "$tmp/nl-err")"; fi
nl_captured=$(cat "$tmp/nl"; echo x)
nl_captured=${nl_captured%x}
nl_want=$'## T\n- note: (empty)\ni\nx\n'
check "newline-ended last value keeps one trailing newline" "$nl_captured" "$nl_want"

run render --help
check "render help exits 0" "$code" "0"
contains "render help prints usage" "$out" "usage: skill-msg render [-h] [--value NAME=VALUE] type"
contains "render help lists the header" "$out" "types:"
contains "render help lists a type" "$out" "  zz-test: Test shape"

cat > "$tpl/zz-other.md" <<'TPL'
---
description: Other shape
values: {}
---

Fixed.
TPL
run render --help
contains "render help discovers a new template" "$out" "  zz-other: Other shape"

run render zz-test --help
want=$(cat <<'BLOCK'
zz-test: Test shape

values:
  title  Short title  [required, scalar]
  note  Optional note  [optional, scalar]
  item  Repeated item  [required, list]
  tag  Optional tag line  [optional, list]
BLOCK
)
check "type help lists placeholders" "$out" "$want"

run render pr-body --value what='Adds render.' --value why='Fixes #207.' --value closes='#207' --value closes='#218' --value how='- One renderer.' --value tests='suite green' --value review='clean'
want=$(cat <<'BLOCK'
## What
Adds render.

## Why
Fixes #207.

## Closes
Closes #207
Closes #218

## How
- One renderer.

## Tests
suite green

## Review
clean

## Evidence
(empty)
BLOCK
)
check "pr-body renders exact sections" "$out" "$want"

run render finish-branch-summary --value branch=feat/x --value head=abc123 --value base=main --value choice=keep --value strategy='(empty)' --value result=kept --value pr='(empty)' --value issue='#12 https://github.com/owner/repo/issues/12' --value tests=green --value evidence='(empty)' --value worktree=.worktrees/feat/x --value branch_cleanup=kept --value queue='parked on PR' --value retrospective_path=.ai/retros/2026-12-20-x.md --value retrospective_proposal='Add a check' --value retrospective_proposal='Write a test' --value next=none
want=$(cat <<'BLOCK'
## Finish branch

- branch: feat/x
- head: abc123
- base: main
- choice: keep
- strategy: (empty)
- result: kept
- pr: (empty)
- issue: #12 https://github.com/owner/repo/issues/12
- tests: green
- evidence: (empty)
- worktree: .worktrees/feat/x
- branch cleanup: kept
- queue: parked on PR
- retrospective:
  - path: .ai/retros/2026-12-20-x.md
  - proposals:
    - Add a check
    - Write a test
- next: none
BLOCK
)
check "finish-branch-summary renders exact block" "$out" "$want"

shipped=$(ls "$tpl"/*.md | grep -v '/zz-' | wc -l)
check "inventory has 46 templates" "$shipped" "46"
names="executing-plans-isolation executing-plans-isolation-protected writing-plans-execution-handoff finish-branch-q4 finish-branch-q4-detached test-driven-development-entry-gate grill-to-spec-spec-gate grill-to-spec-design-question intent-to-scopes-design-question capture-issue-body triage-brief triage-issue-body triage-question-body triage-needs-info triage-marker-comment triage-close-comment pr-body arena-close architect-close spec-to-issue-report spec-from-issue-report triage-report finish-branch-keep finish-branch-tests-failing finish-branch-discard finish-branch-summary git-worktrees-workspace-on-branch git-worktrees-workspace-detached verify-completion-report demo-evidence-report executing-plans-isolated-line test-driven-development-gate-receipt code-review-finding security-review-threat-model security-review-finding dual-blind-review-judge-report dual-blind-review-verdict grill-to-spec-design-closed intent-to-scopes-slice-set intent-to-scopes-publish-report spec-from-issue-park-question orchestration-progress orchestration-decision-required orchestration-blocked orchestration-done publish-ticket-issue-body"
run render --help
for name in $names; do contains "render help lists $name" "$out" "$name"; done
for path in "$tpl"/*.md; do case "$(basename "$path")" in zz-*) continue ;; esac
  name=$(basename "$path" .md)
  run render "$name" --help
  check "$name help exits 0" "$code" "0"
done

# dev-tools/skill-msg/tests/test.sh
run render finish-branch-q4 --value base_branch=main
want=$(cat <<'BLOCK'
## Q4: Integration choice

Implementation complete. What would you like to do?

- **A:** Merge back to main locally
- **B:** Push and create a Pull Request [default]
- **C:** Keep the branch as-is (I'll handle it later)

Reply with the question id and a letter, for example `Q4 B`. Silence takes the default.
BLOCK
)
check "finish-branch-q4 renders standard shape" "$out" "$want"

run render finish-branch-q4-detached
want=$(cat <<'BLOCK'
## Q4: Integration choice

Implementation complete. You're on a detached HEAD (externally managed workspace).

- **A:** Push as new branch and create a Pull Request [default]
- **B:** Keep as-is (I'll handle it later)

Reply with the question id and a letter, for example `Q4 A`. Silence takes the default.
BLOCK
)
check "finish-branch-q4-detached renders standard shape" "$out" "$want"

# dev-tools/skill-msg/tests/test.sh
run render grill-to-spec-design-question --value question_id=Q1 --value decision='Which log line format wins?' --value today_steps='1. The worker writes one line per job.' --value meaning_today='The line hides the failure code.' --value break_failure='A failed job prints the same words as a done job.' --value option_a='Add the failure code at the end' --value option_a_cost='one column wider' --value option_b='Print a second line on failure only' --value option_b_cost='parsers must skip lines' --value why_now='The parser rewrite lands next week.' --value output_a='job alpha E_TIMEOUT' --value output_b='job alpha failed E_TIMEOUT' --value reason='B: Parsers already skip note lines.'
want=$(cat <<'BLOCK'
## Q1: Which log line format wins?

**What happens today**
1. The worker writes one line per job.

The line hides the failure code.

**Where it breaks**
A failed job prints the same words as a done job.

**The options**
- **A:** Add the failure code at the end. Cost: one column wider.
- **B:** Print a second line on failure only. Cost: parsers must skip lines.

**Why now**
The parser rewrite lands next week.

**What each answer looks like**
```
A: job alpha E_TIMEOUT
B: job alpha failed E_TIMEOUT
```

**Default**
- B: Parsers already skip note lines.
Recorded as an assumption in the spec.
BLOCK
)
check "grill design question renders standard shape" "$out" "$want"

run render spec-from-issue-park-question --value question_id=Q1 --value gate_line='Gate: No open question survives in the spec' --value decision='Where does the definition home live?' --value today_steps='1. The draft names no home for definitions.' --value meaning_today='A reader finds no file that owns the definitions.' --value break_failure='A later run cannot cite a home line.' --value option_a='One definitions file under a new ai-path kind' --value option_a_cost='one new ai-path kind' --value option_b='Definitions inside the spec file only' --value option_b_cost='spec grows with every definition' --value why_now='The plan step needs the home before it sizes tasks.' --value output_a='fitness-functions/2026-12-25-billing.md' --value output_b='spec Further Notes hold every definition' --value recommendation='A: One definitions file under a new ai-path kind' --value reason='A name in ai-path keeps one home per topic' --value destination='comment on this issue'
want=$(cat <<'BLOCK'
## Q1: Where does the definition home live?

**Gate line**
Gate: No open question survives in the spec

**What happens today**
1. The draft names no home for definitions.

A reader finds no file that owns the definitions.

**Where it breaks**
A later run cannot cite a home line.

**The options**
- **A:** One definitions file under a new ai-path kind. Cost: one new ai-path kind.
- **B:** Definitions inside the spec file only. Cost: spec grows with every definition.

**Why now**
The plan step needs the home before it sizes tasks.

**What each answer looks like**
```
A: fitness-functions/2026-12-25-billing.md
B: spec Further Notes hold every definition
```

**Recommendation**
- A: One definitions file under a new ai-path kind [default]. Reason: A name in ai-path keeps one home per topic.

**Destination**
comment on this issue

Reply by ID, such as `Q1 A`. A bare ID takes the [default] recommendation. Silence keeps the park.
BLOCK
)
check "park question renders standard shape" "$out" "$want"

run render spec-from-issue-park-question --value question_id=Q1
check "park question refuses a missing decision" "$code" "1"
contains "park question refusal names the field" "$err" "missing required value: decision"

run render intent-to-scopes-design-question --value question_id=Q2 --value decision_title='Payment slice boundary' --value settled_fact='Checkout owns the payment call today.' --value decision='Does payment retry live in checkout or in a new worker?' --value option_a_name='Retry in checkout' --value option_a_shape='one slice' --value option_a_cost='two days' --value option_a_slices='checkout' --value option_b_name='New retry worker' --value option_b_shape='one new slice plus checkout change' --value option_b_cost='one week' --value option_b_slices='checkout, worker' --value recommendation_name='Retry in checkout' --value reason='The worker needs a queue contract first.'
want=$(cat <<'BLOCK'
## Q2: Payment slice boundary

**What we already know**
- Checkout owns the payment call today.

**The decision**
Does payment retry live in checkout or in a new worker?

**The options**

**A:** Retry in checkout
- Shape: one slice
- Cost: two days
- Slices touched: checkout

**B:** New retry worker
- Shape: one new slice plus checkout change
- Cost: one week
- Slices touched: checkout, worker

**Default**
- Retry in checkout: The worker needs a queue contract first.
Recorded as an assumption.
BLOCK
)
check "intent design question renders standard shape" "$out" "$want"

# dev-tools/skill-msg/tests/test.sh
run render grill-to-spec-spec-gate --value decisions=3 --value confidence=90 --value loose='nothing loose'
want=$(cat <<'BLOCK'
## Design tree is closed. 3 decisions settled. CONFIDENCE: ~90% — nothing loose
Write the spec now? (yes / change something)
BLOCK
)
check "spec gate renders standard shape" "$out" "$want"

run render executing-plans-isolation-protected --value branch=feat/x
want=$(cat <<'BLOCK'
## Implementation on `feat/x` needs your explicit consent — choose 1 or 2, or tell me to work here anyway.
BLOCK
)
check "protected branch consent renders standard shape" "$out" "$want"

run render finish-branch-discard --value name=feat/x --value commit_list=abc123 --value path=.worktrees/feat-x
want=$(cat <<'BLOCK'
## This will permanently delete:
- Branch feat/x
- All commits: abc123
- Worktree at .worktrees/feat-x

Type 'discard' to confirm.
BLOCK
)
check "discard confirmation renders standard shape" "$out" "$want"

# dev-tools/skill-msg/tests/test.sh
run render executing-plans-isolation --value root=/repo --value branch=feat/x --value branch_name=feat-x --value state=clean
want=$(cat <<'BLOCK'
## Before I write any code: how should this plan's work be isolated?

Current state: /repo on branch `feat/x` (clean).

- **A:** Worktree (location per `git-worktrees`, fallback `.worktrees/feat-x` if skill not found) — your current branch and working
  directory stay untouched; the code lands in a second checkout [default]
- **B:** New branch in place — `git checkout -b feat-x`; one directory, no
  second checkout, uncommitted files carry over
- **C:** Work in place on `feat/x` — no new branch; this is not main/master/develop

Reply A, B, or C.
BLOCK
)
check "isolation ask renders standard shape" "$out" "$want"

run render test-driven-development-entry-gate --value recommendation=Inline --value reason='it keeps the queue honest'
want=$(cat <<'BLOCK'
## No plan and no claim backs this change.
- **File:** I create the issue, route it, and stop. The queue builds it later.
- **Inline:** I write a short spec-and-plan note to the inline directory and build it here.

**Default**
- Inline: it keeps the queue honest
BLOCK
)
check "entry gate renders standard shape" "$out" "$want"

run render writing-plans-execution-handoff --value plan_path=.ai/plans/example --value recommended=Subagent-Driven --value why='It has five tasks and touches six files.' --value 'a_default= [default]' --value 'b_default=' --value 'isolation_block=' --value iso_reply_line='Reply A or B. Silence takes the recommended option.'
want=$(cat <<'BLOCK'
## Plan complete and saved to `.ai/plans/example`. Two execution options:

Recommended: Subagent-Driven. It has five tasks and touches six files.

- **A:** Subagent-Driven: fresh subagent per task, review between tasks. [default]
- **B:** Inline Execution: execute in this session with executing-plans, checkpoints between tasks.

Reply A or B. Silence takes the recommended option.
BLOCK
)
check "execution handoff renders Subagent-Driven as the pick" "$out" "$want"

run render writing-plans-execution-handoff --value plan_path=.ai/plans/small --value 'recommended=Inline Execution' --value why='It has one task and touches one file.' --value 'a_default=' --value 'b_default= [default]' --value 'isolation_block=' --value iso_reply_line='Reply A or B. Silence takes the recommended option.'
want=$(cat <<'BLOCK'
## Plan complete and saved to `.ai/plans/small`. Two execution options:

Recommended: Inline Execution. It has one task and touches one file.

- **A:** Subagent-Driven: fresh subagent per task, review between tasks.
- **B:** Inline Execution: execute in this session with executing-plans, checkpoints between tasks. [default]

Reply A or B. Silence takes the recommended option.
BLOCK
)
check "execution handoff renders Inline as the pick" "$out" "$want"

run render writing-plans-execution-handoff --value plan_path=.ai/plans/example --value recommended=Subagent-Driven --value why='It has five tasks and touches six files.' --value 'a_default= [default]' --value 'b_default=' --value isolation_block="
How should this plan's work be isolated? Current state: /repo on branch \`feat/x\` (4 uncommitted files).

- **1:** Worktree (location per \`git-worktrees\`, fallback \`.worktrees/feat-x\` if skill not found) — your current branch and working directory stay untouched; the code lands in a second checkout
- **2:** New branch in place [default] — \`git checkout -b feat-x\`; one directory, no second checkout, uncommitted files carry over
- **3:** Work in place on \`feat/x\` — no new branch; this is not main/master/develop" --value iso_reply_line='Reply with one execution letter and one isolation number, such as `B 2`. Silence takes the recommended option and isolation choice 2.'
want=$(cat <<'BLOCK'
## Plan complete and saved to `.ai/plans/example`. Two execution options:

Recommended: Subagent-Driven. It has five tasks and touches six files.

- **A:** Subagent-Driven: fresh subagent per task, review between tasks. [default]
- **B:** Inline Execution: execute in this session with executing-plans, checkpoints between tasks.

How should this plan's work be isolated? Current state: /repo on branch `feat/x` (4 uncommitted files).

- **1:** Worktree (location per `git-worktrees`, fallback `.worktrees/feat-x` if skill not found) — your current branch and working directory stay untouched; the code lands in a second checkout
- **2:** New branch in place [default] — `git checkout -b feat-x`; one directory, no second checkout, uncommitted files carry over
- **3:** Work in place on `feat/x` — no new branch; this is not main/master/develop
Reply with one execution letter and one isolation number, such as `B 2`. Silence takes the recommended option and isolation choice 2.
BLOCK
)
check "execution handoff renders the combined question" "$out" "$want"

run render writing-plans-execution-handoff --value plan_path=.ai/plans/example --value recommended=Subagent-Driven --value why='It has five tasks and touches six files.' --value 'a_default= [default]' --value 'b_default=' --value isolation_block="
How should this plan's work be isolated? Current state: /repo on branch \`main\` (clean).
## Implementation on \`main\` needs your explicit consent — choose 1 or 2, or tell me to work here anyway.

- **1:** Worktree (location per \`git-worktrees\`, fallback \`.worktrees/feat-x\` if skill not found) — your current branch and working directory stay untouched; the code lands in a second checkout
- **2:** New branch in place [default] — \`git checkout -b feat-x\`; one directory, no second checkout, uncommitted files carry over" --value iso_reply_line='Reply with one execution letter and one isolation number, such as `B 2`. Silence takes the recommended option and isolation choice 2.'
want=$(cat <<'BLOCK'
## Plan complete and saved to `.ai/plans/example`. Two execution options:

Recommended: Subagent-Driven. It has five tasks and touches six files.

- **A:** Subagent-Driven: fresh subagent per task, review between tasks. [default]
- **B:** Inline Execution: execute in this session with executing-plans, checkpoints between tasks.

How should this plan's work be isolated? Current state: /repo on branch `main` (clean).
## Implementation on `main` needs your explicit consent — choose 1 or 2, or tell me to work here anyway.

- **1:** Worktree (location per `git-worktrees`, fallback `.worktrees/feat-x` if skill not found) — your current branch and working directory stay untouched; the code lands in a second checkout
- **2:** New branch in place [default] — `git checkout -b feat-x`; one directory, no second checkout, uncommitted files carry over
Reply with one execution letter and one isolation number, such as `B 2`. Silence takes the recommended option and isolation choice 2.
BLOCK
)
check "protected combined handoff renders exact" "$out" "$want"

run render writing-plans-execution-handoff --value plan_path=.ai/plans/example --value recommended=Subagent-Driven --value why='It has five tasks and touches six files.' --value 'a_default= [default]' --value 'b_default=' --value 'isolation_block='
contains "missing iso_reply_line is refused" "$err" "missing required value: iso_reply_line"

run render writing-plans-execution-handoff --value plan_path=.ai/plans/small --value 'recommended=Inline Execution' --value why='It has one task and touches one file.' --value 'a_default='
contains "blank value refused when a required field is missing" "$err" "missing required value: b_default"

# dev-tools/skill-msg/tests/test.sh
run render intent-to-scopes-slice-set --value source='doc .ai/reqs/payments.md' --value fit='FIT VERDICT: doc — outcomes 2, size 14 tasks, bounded 3 pieces' --value slice_1_name=Auth --value slice_1_outcome='Users sign in.' --value slice_1_does_not='Password reset.' --value slice_2_name=Billing --value slice_2_outcome='Users pay.' --value slice_2_does_not='Refunds.' --value slice_2_blocked_by='Auth' --value fog_count=2 --value out_of_scope='Mobile apps.'
want=$(cat <<'BLOCK'
## Slices, in order. Risk first, not ease.

**Source**  
doc .ai/reqs/payments.md

**Fit verdict**  
FIT VERDICT: doc — outcomes 2, size 14 tasks, bounded 3 pieces

### 1. Auth

**Outcome**
Users sign in.

**Does not do**
Password reset.

**Blocked by**
nothing

### 2. Billing

**Outcome**
Users pay.

**Does not do**
Refunds.

**Blocked by**
Auth

### Kept out of the slice set

**Fog**  
2 areas, listed on the parent, not ticketed yet.

**Out of scope**  
Mobile apps.

Cut it or keep it? (yes / change)
BLOCK
)
check "slice set renders standard shape" "$out" "$want"

run render intent-to-scopes-slice-set --value source='doc .ai/reqs/payments.md' --value slice_1_name=Auth --value slice_1_outcome='Users sign in.' --value slice_1_does_not='Password reset.' --value slice_2_name=Billing --value slice_2_outcome='Users pay.' --value slice_2_does_not='Refunds.' --value slice_2_blocked_by='Auth' --value fog_count=2 --value out_of_scope='Mobile apps.'
contains "slice set refusal names fit" "$err" "missing required value: fit"

run render triage-needs-info --value established_facts='The bug repeats on demand.' --value established_facts='Version one shows it.' --value needed_info='Which command fails?'
want=$(cat <<'BLOCK'
## Triage Notes

**What we've established so far:**
- The bug repeats on demand.
- Version one shows it.

**What we still need from you (@reporter):**
- Which command fails?
BLOCK
)
check "needs-info renders standard shape" "$out" "$want"

if grep -rq "❓" "$tpl"; then bad "no emoji question mark in templates"; else ok "no emoji question mark in templates"; fi

# dev-tools/skill-msg/tests/test.sh
run render demo-evidence-report --value bundle_path=bundle --value medium='screen recording' --value not_captured='audio'
want=$(cat <<'BLOCK'
## Evidence
- bundle: bundle
- medium: screen recording
- not captured: audio
BLOCK
)
check "evidence report renders standard shape" "$out" "$want"

run render security-review-threat-model --value assets=A --value actors=B --value boundaries=C --value entrypoints=D --value change_in_posture=E
want=$(cat <<'BLOCK'
## Threat model
- Assets: A
- Actors: B
- Boundaries: C
- Entrypoints: D
- Change in posture: E
BLOCK
)
check "threat model renders standard shape" "$out" "$want"

# dev-tools/skill-msg/tests/test.sh
run render finish-branch-tests-failing --value failures=2 --value details='test_x failed'
want=$(cat <<'BLOCK'
## Tests failing (2 failures)
Must fix before completing:

test_x failed
BLOCK
)
check "failing tests report renders standard shape" "$out" "$want"

run render dual-blind-review-verdict --value target=T --value round=1 --value counts='0 severe' --value fixed=F --value outstanding='(empty)' --value final_line='JUDGMENT approved'
want=$(cat <<'BLOCK'
## Verdict
- **Target identity** — T
- **Round reached** — 1
- **Counts** — 0 severe
- **What was fixed** — F
- **Outstanding items** — (empty)
- **Final line** — JUDGMENT approved
BLOCK
)
check "verdict renders standard shape" "$out" "$want"

run render intent-to-scopes-publish-report --value source='doc .ai/reqs/payments.md' --value fit='FIT VERDICT: doc — outcomes 2, size 14 tasks, bounded 3 pieces' --value slug='`intent/intent-x.md` (read it with `ai-path get intent --name intent-x.md`)' --value epic_number=9 --value epic_title=Payments --value slices='#11 Checkout, blocked by #10 Auth' --value next_slice=Auth --value partial='none'
want=$(cat <<'BLOCK'
## Split published

**Source**  
doc .ai/reqs/payments.md

**Fit verdict**  
FIT VERDICT: doc — outcomes 2, size 14 tasks, bounded 3 pieces

**Intent file**  
`intent/intent-x.md` (read it with `ai-path get intent --name intent-x.md`)

**Epic**  
#9 — Payments

**Slices**  
- #11 Checkout, blocked by #10 Auth

**Pick up next**  
`grill-to-spec` on Auth.

**Partial?**  
none
BLOCK
)
check "intent publish report renders standard shape" "$out" "$want"

run render intent-to-scopes-publish-report --value fit='FIT VERDICT: doc — outcomes 2, size 14 tasks, bounded 3 pieces' --value epic_number=9 --value epic_title=Payments --value slices='#10 Auth' --value next_slice=Auth --value partial='none'
contains "publish report refusal names source" "$err" "missing required value: source"

run render triage-brief --value category=bug --value priority=normal --value route=agent:spec --value why='confirmed crash' --value issue_title='Crash on save' --value body_sketch='Outcome and boundary.'
want=$(cat <<'BLOCK'
## Triage brief
- Category: bug
- Priority: normal
- Route: agent:spec
- Why: confirmed crash
- Issue title: Crash on save
- Body sketch: Outcome and boundary.
- Default taken: (empty)
BLOCK
)
check "triage brief renders standard shape" "$out" "$want"

run render triage-brief --value category=bug --value priority=normal --value route=agent:spec --value why='confirmed crash' --value issue_title='Crash on save' --value body_sketch='Outcome and boundary.' --value defaults='priority normal by default' --value defaults='version unknown, not route-deciding'
want=$(cat <<'BLOCK'
## Triage brief
- Category: bug
- Priority: normal
- Route: agent:spec
- Why: confirmed crash
- Issue title: Crash on save
- Body sketch: Outcome and boundary.
- Default taken: priority normal by default
- Default taken: version unknown, not route-deciding
BLOCK
)
check "triage brief renders defaults list" "$out" "$want"

run render verify-completion-report --value source_file=spec.md --value criteria=3 --value not_covered='visual check'
want=$(cat <<'BLOCK'
## Verification
- Contract: spec.md, all 3 criteria verified against tests
- Not covered: visual check
BLOCK
)
check "verify completion report renders standard shape" "$out" "$want"

run render orchestration-progress --value recipient=orchestrator --value subject='Envelope rollout' --value progress='Templates drafted.' --value next_step='Review, then send.' --value detail=/tmp/detail.md
want=$(cat <<'BLOCK'
To: orchestrator
Subject: Envelope rollout
Kind: progress

Templates drafted.

Next step: Review, then send.
Detail: /tmp/detail.md
BLOCK
)
check "progress envelope renders exact text" "$out" "$want"

run render orchestration-progress --value recipient=o --value subject=s --value progress=p
check "progress envelope without next step exits 1" "$code" "1"
contains "progress refusal names next step" "$err" "missing required value: next_step"

run render orchestration-decision-required --value recipient=orchestrator --value subject='Retry shape' --value decision='Where does retry live?' --value options='A: In checkout' --value options='B: New worker' --value default='A: In checkout, because one slice holds it.'
want=$(cat <<'BLOCK'
To: orchestrator
Subject: Retry shape
Kind: decision-required

Where does retry live?

Options:
- A: In checkout
- B: New worker

Default: A: In checkout, because one slice holds it.
Detail: (empty)
BLOCK
)
check "decision envelope renders exact text" "$out" "$want"

run render orchestration-decision-required --value recipient=o --value subject=s --value decision=d --value default=x
check "decision envelope without options exits 1" "$code" "1"
contains "decision refusal names options" "$err" "missing required value: options"

run render orchestration-decision-required --value recipient=o --value subject=s --value decision=d --value options='A: One'
check "decision envelope without default exits 1" "$code" "1"
contains "decision refusal names default" "$err" "missing required value: default"

run render orchestration-blocked --value recipient=orchestrator --value subject='Envelope rollout' --value blocker='Render exits 1 on a missing field.' --value needed='A decision on the field list.' --value detail=/tmp/report.md
want=$(cat <<'BLOCK'
To: orchestrator
Subject: Envelope rollout
Kind: blocked

Blocker: Render exits 1 on a missing field.
Needed: A decision on the field list.
Detail: /tmp/report.md
BLOCK
)
check "blocked envelope renders exact text" "$out" "$want"

run render orchestration-blocked --value recipient=o --value subject=s --value blocker=b --value needed=n
check "blocked envelope without detail exits 1" "$code" "1"
contains "blocked refusal names detail" "$err" "missing required value: detail"

run render orchestration-done --value recipient=orchestrator --value subject='Envelope rollout' --value outcome='Four envelope types render.' --value evidence='PR open with exact gate results' --value detail=/tmp/report.md
want=$(cat <<'BLOCK'
To: orchestrator
Subject: Envelope rollout
Kind: done

Four envelope types render.

Evidence: PR open with exact gate results
Detail: /tmp/report.md
BLOCK
)
check "done envelope renders exact text" "$out" "$want"

run render orchestration-done --value recipient=o --value subject=s --value outcome=x --value detail=d
check "done envelope without evidence exits 1" "$code" "1"
contains "done refusal names evidence" "$err" "missing required value: evidence"

run render orchestration-done --value recipient=o --value subject=s --value outcome= --value evidence=e --value detail=d
check "done envelope with blank outcome exits 1" "$code" "1"
contains "blank refusal names outcome" "$err" "empty value: outcome"

run render orchestration-done --value recipient=o --value subject=s --value outcome=x --value evidence=e --value detail=d --value status=done
check "done envelope with unknown value exits 1" "$code" "1"
contains "unknown value refusal lists valid fields" "$err" "valid values"

run render publish-ticket-issue-body --value report='The tray icon stays grey after I enable the group.' --value source='Handed over in chat by a human.'
want=$(cat <<'BLOCK'
## What
The tray icon stays grey after I enable the group.

## Source
Handed over in chat by a human.
BLOCK
)
check "publish-ticket issue body renders exact sections" "$out" "$want"

run render publish-ticket-issue-body --value source='Handed over in chat.'
check "publish-ticket body without report exits 1" "$code" "1"
contains "publish-ticket body refusal names report" "$err" "missing required value: report"

run render publish-ticket-issue-body --value report='Something broke.'
check "publish-ticket body without source exits 1" "$code" "1"
contains "publish-ticket body refusal names source" "$err" "missing required value: source"

# --- chain commands ---
chain_map() {
cat > "$tmp/zz-chain.json" <<'JSON'
{
  "id": "fixture-chain",
  "start": "q4",
  "links": {
    "q4": {"kind": "question", "template": "zz-test", "default": "C", "next": {"A": "q5", "B": "decision", "C": null}},
    "q5": {"kind": "question", "template": "zz-test", "default": "B", "next": {"A": "decision", "B": "decision", "C": null}},
    "decision": {"kind": "decision", "text": "merge_strategy: {{merge_strategy}}"}
  }
}
JSON
}
state_field() { python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); v=d.get(sys.argv[2]); print("" if v is None else ",".join(v) if isinstance(v,list) else ",".join(k+"="+v[k] for k in sorted(v)) if isinstance(v,dict) else v)' "$tmp/state.json" "$1"; }
chain_start() { chain_map; run chain start --map "$tmp/zz-chain.json" --state "$tmp/state.json" --value title=first --value item=one --value merge_strategy=squash; }
rm -f "$tmp/state.json"
run render zz-test --value title=first --value item=one
chain_want="$out"
chain_start
check "chain start exits 0" "$code" "0"
check "chain start prints first block" "$out" "$chain_want"
check "chain start pending q4" "$(state_field pending)" "q4"
check "chain start shown q4" "$(state_field shown)" "q4"
cp "$tmp/state.json" "$tmp/state-before.json"
run chain answer --state "$tmp/state.json" --id q4 --letter Z
check "chain answer bad letter exits 1" "$code" "1"
contains "chain answer bad letter error" "$err" "error: bad letter Z"
if cmp -s "$tmp/state.json" "$tmp/state-before.json"; then ok "chain answer bad letter leaves state"; else bad "chain answer bad letter leaves state" "state bytes changed"; fi
chain_start
run chain answer --state "$tmp/state.json" --id q4 --letter A
check "chain answer exits 0" "$code" "0"
check "chain answer stdout empty" "$out" ""
run chain next --state "$tmp/state.json"
check "chain next follow-up exits 0" "$code" "0"
check "chain next prints q5 block" "$out" "$chain_want"
check "chain next pending q5" "$(state_field pending)" "q5"
check "chain next shown q4 q5" "$(state_field shown)" "q4,q5"
run chain answer --state "$tmp/state.json" --id q5 --letter A
check "chain answer q5 exits 0" "$code" "0"
run chain next --state "$tmp/state.json"
check "chain decision exits 0" "$code" "0"
check "chain decision prints text" "$out" "merge_strategy: squash"
if [ ! -e "$tmp/state.json" ]; then ok "chain decision removes state"; else bad "chain decision removes state" "state still exists"; fi
chain_start
run chain answer --state "$tmp/state.json" --id q4 --letter C
check "chain keep answer exits 0" "$code" "0"
run chain next --state "$tmp/state.json"
check "chain keep next exits 0" "$code" "0"
check "chain keep next stdout empty" "$out" ""
if [ ! -e "$tmp/state.json" ]; then ok "chain keep removes state"; else bad "chain keep removes state" "state still exists"; fi
chain_start
run chain next --state "$tmp/state.json"
check "chain missing answer exits 0" "$code" "0"
check "chain missing answer stdout empty" "$out" ""
if [ ! -e "$tmp/state.json" ]; then ok "chain missing answer removes state"; else bad "chain missing answer removes state" "state still exists"; fi
# Variant map: q4 default C leads to q5, so state survives and answers/assumed are inspectable.
cat > "$tmp/zz-chain.json" <<'JSON'
{
  "id": "fixture-chain",
  "start": "q4",
  "links": {
    "q4": {"kind": "question", "template": "zz-test", "default": "C", "next": {"A": "q5", "B": "decision", "C": "q5"}},
    "q5": {"kind": "question", "template": "zz-test", "default": "B", "next": {"A": "decision", "B": "decision", "C": null}},
    "decision": {"kind": "decision", "text": "merge_strategy: {{merge_strategy}}"}
  }
}
JSON
run chain start --map "$tmp/zz-chain.json" --state "$tmp/state.json" --value title=first --value item=one --value merge_strategy=squash
run chain next --state "$tmp/state.json"
check "chain missing answer variant exits 0" "$code" "0"
check "chain missing answer records default" "$(state_field answers)" "q4=C"
check "chain missing answer records assumed" "$(state_field assumed)" "q4"
check "chain missing answer variant prints q5" "$out" "$chain_want"
run chain next --state "$tmp/nope.json"
check "chain missing state exits 1" "$code" "1"
contains "chain missing state error" "$err" "error: state file not found"
run chain answer --state "$tmp/state.json"
check "chain missing flag exits 2" "$code" "2"
contains "chain missing flag error" "$err" "error:"
run chain bogus
check "chain unknown subcommand exits 2" "$code" "2"
contains "chain unknown subcommand error" "$err" "error:"
run chain start -h
check "chain help exits 0" "$code" "0"
contains "chain help usage" "$out" "usage: skill-msg chain <start|answer|next> ..."
cat > "$tmp/zz-bad-chain.json" <<'JSON'
{
  "id": "fixture-chain",
  "start": "nope",
  "links": {
    "q4": {"kind": "question", "template": "zz-test", "default": "C", "next": {"A": "q5", "B": "decision", "C": null}},
    "q5": {"kind": "question", "template": "zz-test", "default": "B", "next": {"A": "decision", "B": "decision", "C": null}},
    "decision": {"kind": "decision", "text": "merge_strategy: {{merge_strategy}}"}
  }
}
JSON
rm -f "$tmp/bad-state.json"
run chain start --map "$tmp/zz-bad-chain.json" --state "$tmp/bad-state.json" --value title=first --value item=one --value merge_strategy=squash
check "chain bad map exits 1" "$code" "1"
contains "chain bad map error" "$err" "error:"
if [ ! -e "$tmp/bad-state.json" ]; then ok "chain bad map creates no state"; else bad "chain bad map creates no state" "state exists"; fi

# --- live finish-branch chain maps ---
live_q4_map="$here/../../../skills/ship/finish-branch/assets/chain-q4.json"
live_detached_map="$here/../../../skills/ship/finish-branch/assets/chain-q4-detached.json"
rm -f "$tmp/live-state.json"
run chain start --map "$live_q4_map" --state "$tmp/live-state.json" --value base_branch=main --value merge_strategy=squash
check "live Q4 map start exits 0" "$code" "0"
case "$out" in "## Q4: Integration choice"*) ok "live Q4 map routes merge to strategy decision start" ;; *) bad "live Q4 map routes merge to strategy decision start" "got: $out" ;; esac
run chain answer --state "$tmp/live-state.json" --id Q4 --letter A
check "live Q4 map answer A exits 0" "$code" "0"
run chain next --state "$tmp/live-state.json"
check "live Q4 map next exits 0" "$code" "0"
check "live Q4 map routes merge to strategy decision next" "$out" "merge_strategy: squash"
if [ ! -e "$tmp/live-state.json" ]; then ok "live Q4 map routes merge to strategy decision removes state"; else bad "live Q4 map routes merge to strategy decision removes state" "state still exists"; fi
rm -f "$tmp/live-state.json"
run chain start --map "$live_detached_map" --state "$tmp/live-state.json" --value base_branch=main --value merge_strategy=squash
check "live detached map start exits 0" "$code" "0"
contains "live detached map keep answer ends start has A" "$out" "**A:**"
contains "live detached map keep answer ends start has B" "$out" "**B:**"
run chain answer --state "$tmp/live-state.json" --id Q4 --letter B
check "live detached map answer B exits 0" "$code" "0"
run chain next --state "$tmp/live-state.json"
check "live detached map keep answer ends next exits 0" "$code" "0"
check "live detached map keep answer ends next empty" "$out" ""
if [ ! -e "$tmp/live-state.json" ]; then ok "live detached map keep answer ends removes state"; else bad "live detached map keep answer ends removes state" "state still exists"; fi
rm -f "$tmp/live-state.json"
run chain start --map "$live_q4_map" --state "$tmp/live-state.json" --value base_branch=main --value merge_strategy=squash
check "live Q4 map silence start exits 0" "$code" "0"
run chain next --state "$tmp/live-state.json"
check "live Q4 map silence next exits 0" "$code" "0"
check "live Q4 map silence routes merge to strategy decision next" "$out" "merge_strategy: squash"
if [ ! -e "$tmp/live-state.json" ]; then ok "live Q4 map silence removes state"; else bad "live Q4 map silence removes state" "state still exists"; fi
rm -f "$tmp/live-state.json"
run chain start --map "$live_detached_map" --state "$tmp/live-state.json" --value base_branch=main --value merge_strategy=squash
check "live detached map silence start exits 0" "$code" "0"
run chain next --state "$tmp/live-state.json"
check "live detached map silence next exits 0" "$code" "0"
check "live detached map silence routes merge to strategy decision next" "$out" "merge_strategy: squash"
if [ ! -e "$tmp/live-state.json" ]; then ok "live detached map silence removes state"; else bad "live detached map silence removes state" "state still exists"; fi

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
