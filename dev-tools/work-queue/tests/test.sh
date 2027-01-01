#!/usr/bin/env bash
# Self-contained test for the work-queue tool. Builds a scratch repo and a fake gh, runs
# every command, and asserts on exit codes and on the resulting issue state.
#
#   scripts/test.sh          exits 0 when every check passes
#
# Needs bash, jq, python3. Nothing touches GitHub.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
queue="$here/../bin/work-queue"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

mkdir -p "$tmp/bin" "$tmp/work/.ai/specs" "$tmp/work/.ai/plans"
cat > "$tmp/bin/gh" <<EOF
#!/usr/bin/env bash
exec python3 "$here/fake_gh.py" "\$@"
EOF
chmod +x "$tmp/bin/gh"

export FAKEGH_STATE="$tmp/state.json"
export FAKEGH_LOGIN=chew-test
export PATH="$tmp/bin:$PATH"

pass=0 fail=0
ok()   { pass=$((pass + 1)); printf '  ok   %s\n' "$1"; }
bad()  { fail=$((fail + 1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check() { [ "$2" = "$3" ] && ok "$1" || bad "$1" "expected [$3] got [$2]"; }
has()  { case " $2 " in *" $1 "*) ok "$3" ;; *) bad "$3" "missing '$1' in [$2]" ;; esac; }
hasnt() { case " $2 " in *" $1 "*) bad "$3" "unexpected '$1' in [$2]" ;; *) ok "$3" ;; esac; }
contains() { case "$2" in *"$1"*) ok "$3" ;; *) bad "$3" "no '$1' in output: $2" ;; esac; }

newrepo() {
  rm -rf "$tmp/work"; mkdir -p "$tmp/work/.ai/specs" "$tmp/work/.ai/plans"
  cd "$tmp/work" || exit 1
}

seed() {
  python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
issues = [
  dict(number=1, state="OPEN", title="epic: messaging",
       body="## Intent\nindex only\n", labels=[], assignees=[], comments=[]),
  dict(number=2, state="OPEN", title="scope: two transports",
       body="## Outcome\ntwo transports work\n\n## Boundary\nno media yet\n\n## Depends on\nNone\n",
       labels=["kind:feature", "priority:normal"], assignees=[], comments=[]),
  dict(number=3, state="OPEN", title="scope: blocked slice",
       body="## Outcome\nx\n\n## Boundary\ny\n",
       labels=["kind:feature", "priority:normal"], assignees=[], comments=[], blocked_by=[2]),
  dict(number=4, state="OPEN", title="bug: missing label",
       body="no headings here\n", labels=[], assignees=[], comments=[]),
  dict(number=5, state="OPEN", title="already built",
       body="## Outcome\nz\n\n## Boundary\nz\n",
       labels=["kind:task", "priority:normal"], assignees=[], comments=[]),
  dict(number=6, state="CLOSED", title="closed but queued",
       body="x\n", labels=[], assignees=[], comments=[]),
]
json.dump({"labels": [], "issues": issues, "next": 20}, open(sys.argv[1], "w"), indent=1)
PY
}

unblock_3() {
  jq '(.issues[] | select(.number==3)).blocked_by = []' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
}

block_3() {
  jq '(.issues[] | select(.number==3)).blocked_by = [2]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
}

field() { jq -r --argjson n "$1" --arg f "$2" \
  '(.issues[] | select(.number==$n)) | .[$f] | if type=="array" then join(" ") else tostring end' "$FAKEGH_STATE"; }
labels_of_issue() { field "$1" labels; }
marker_on() { # $1 issue, $2 comment body
  python3 - "$FAKEGH_STATE" "$1" "$2" <<'PY'
import json, sys
p, n, body = sys.argv[1], int(sys.argv[2]), sys.argv[3]
d = json.load(open(p))
d["next_comment"] = d.get("next_comment", 0) + 1
for i in d["issues"]:
    if i["number"] == n:
        i["comments"].append({"id": d["next_comment"], "body": body, "author": "chew-test"})
json.dump(d, open(p, "w"), indent=1)
PY
}
approval_on() { # $1 issue, $2 spec path: post a valid approval marker for that spec
  PYTHONPATH="$here/.." python3 - "$FAKEGH_STATE" "$1" "$2" <<'PY'
import json, sys
from pathlib import Path
from work_queue import artefacts
from work_queue.commands import _approval_hash
state_path, n, spec_path = sys.argv[1], int(sys.argv[2]), sys.argv[3]
topic = artefacts.frontmatter_field(spec_path, "topic")
revision = artefacts.frontmatter_field(spec_path, "revision") or "1"
marked = f"<!-- spec: {topic} -->\n\n" + artefacts.body_without_frontmatter(spec_path)
d = json.load(open(state_path))
for i in d["issues"]:
    if i["number"] == n:
        published = ""
        for c in i.get("comments", []):
            if str(c.get("body", "")).startswith("<!-- spec:"):
                published = str(c["body"])
        if not published and str(i.get("body", "")).lstrip().startswith("<!-- spec:"):
            published = str(i["body"])
        if not published or _approval_hash(published, n) != _approval_hash(marked, n):
            d["next_comment"] = d.get("next_comment", 0) + 1
            i.setdefault("comments", []).append({"id": d["next_comment"], "body": marked, "author": "chew-test"})
            published = marked
        sha = _approval_hash(marked, n)
        marker = f"<!-- approve: rev={revision} spec={Path(spec_path).name} sha256:{sha} by=chew-test topic={topic} -->"
        d["next_comment"] = d.get("next_comment", 0) + 1
        i.setdefault("comments", []).append({"id": d["next_comment"], "body": marker + "\nApproved.\nHuman approval.", "author": "chew-test"})
        artefacts.set_frontmatter_fields(spec_path, {"approved": "chew-test"})
json.dump(d, open(state_path, "w"), indent=1)
PY
}
seed_pr() { # $1 number, $2 state, $3 head branch
  python3 - "$FAKEGH_STATE" "$1" "$2" "$3" <<'PY'
import json, sys
p, num, state, head = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
d = json.load(open(p)); d.setdefault("prs", []).append(
    {"number": num, "state": state, "headRefName": head, "baseRefName": "main", "mergedAt": "2026-01-01T00:00:00Z" if state == "MERGED" else None})
json.dump(d, open(p, "w"), indent=1)
PY
}
last_comment() { jq -r --argjson n "$1" \
  '(.issues[] | select(.number==$n)) | .comments | last | .body // ""' "$FAKEGH_STATE"; }
claim_clean() { # claim with every ambient harness marker and session variable removed
  env -u PI_ROAM -u PI_ROAM_SESSION_ID -u KILO_PID -u PI_CODING_AGENT -u AI_AGENT \
    -u PI_SESSION_ID -u CLAUDECODE -u CLAUDE_CODE_SESSION_ID -u CODEX_SESSION_ID \
    -u CODEX_VERSION -u OPENCODE -u OPENCODE_SESSION_ID -u COPILOT_CLI \
    -u COPILOT_AGENT_SESSION_ID -u QWEN_CODE_CLI -u QWEN_CODE_SESSION_ID \
    -u AGENT -u AGENT_SESSION_ID -u GOOSE_TERMINAL "$@"
}
# dev-tools/work-queue/tests/test.sh
add_issue() { # $1 issue number: append an open issue with a short body and no labels
  jq --argjson n "$1" '.issues += [{"number": $n, "state": "OPEN", "title": "probe \($n)", "body": "x\n", "labels": [], "assignees": [], "comments": []}]' "$FAKEGH_STATE" > "$tmp/add.edit" && cp "$tmp/add.edit" "$FAKEGH_STATE"
}
move_to_spec() { # $1 issue: give it a triage marker, a kind, a priority, and the spec rung
  local n=$1
  marker_on "$n" '<!-- triage: probe -->'
  "$queue" kind --issue "$n" --to kind:task >/dev/null 2>&1
  "$queue" priority --issue "$n" --to priority:normal >/dev/null 2>&1
  "$queue" move --issue "$n" --to agent:spec >/dev/null 2>&1
}
probe_claim() { # $1 issue, rest "VAR=value" assignments: claim the issue with those variables set
  local n=$1; shift
  move_to_spec "$n"
  claim_clean "$@" "$queue" claim --stage agent:spec --issue "$n" >/dev/null 2>&1
}
revise_fixture() {
  newrepo
  seed
  "$queue" init >/dev/null
  printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nrepo: o/r\nissue: 2\nspec_in: comment\nrevision: 2\nbase: abc123\ntouches:\n  - path/one.py\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/two.md
  marker_on 2 '<!-- spec: two-transports -->

## Problem Statement
x

## Success Criteria
x'
  approval_on 2 .ai/specs/two.md
  "$queue" move --issue 2 --to agent:plan --spec .ai/specs/two.md >/dev/null 2>&1
  claim_clean "$queue" claim --stage agent:plan --issue 2 >/dev/null 2>&1
}

# Labels init creates, counted from the vocabulary itself. Adding a label to
# labels.py needs no edit here.
vocab_count=$(PYTHONPATH="$here/.." python3 -c 'from work_queue.labels import STATE_VOCAB, VOCAB; print(len(VOCAB) + len(STATE_VOCAB))')

echo "T1 init"
newrepo; seed
"$queue" init >/dev/null; check "init exit" "$?" "0"
check "vocabulary labels landed" "$(jq '.labels | length' "$FAKEGH_STATE")" "$vocab_count"
check "colour of agent:build" "$(jq -r '.labels[] | select(.name=="agent:build").color' "$FAKEGH_STATE")" "0E8A16"
check "every label has a description" "$(jq -r '[.labels[] | select(.description=="")] | length' "$FAKEGH_STATE")" "0"
"$queue" init >/dev/null; check "init is idempotent" "$(jq '.labels | length' "$FAKEGH_STATE")" "$vocab_count"

echo "T2 move to agent:plan with no spec"
"$queue" move --issue 2 --to agent:plan >/dev/null 2>&1; check "exit 1" "$?" "1"
hasnt "agent:plan" "$(labels_of_issue 2)" "nothing changed"

echo "T3 spec without a Problem Statement"
printf -- '---\ntopic: x\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Something\n' > .ai/specs/bad.md
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/bad.md >/dev/null 2>&1; check "exit 1" "$?" "1"

echo "T4 move to agent:plan with a good spec and a marker"
rm .ai/specs/bad.md
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/good.md
marker_on 2 '<!-- spec: two-transports -->

## Problem Statement
x'
approval_on 2 .ai/specs/good.md
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/good.md >/dev/null 2>&1; check "exit 0" "$?" "0"
has "agent:plan" "$(labels_of_issue 2)" "label applied"

echo "T4b an un-updated issue: field is refused with a usable message"
printf -- '---\ntopic: t\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/zero.md
out=$("$queue" move --issue 2 --to agent:plan --spec .ai/specs/zero.md 2>&1); check "exit 1" "$?" "1"
contains "issue: 2" "$out" "message says what to write"
rm .ai/specs/zero.md

echo "T5 plan without a seal"
mkdir -p .ai/plans/2026-01-01-x
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/00-index.md
"$queue" move --issue 2 --to agent:build --plan .ai/plans/2026-01-01-x/00-index.md >/dev/null 2>&1
check "exit 1" "$?" "1"

echo "T6 move to agent:build with a sealed plan"
(cd .ai/plans/2026-01-01-x && sha256sum 00-index.md > SEAL.sha256)
"$queue" move --issue 2 --to agent:build --plan .ai/plans/2026-01-01-x/00-index.md >/dev/null 2>&1
check "exit 0" "$?" "0"
has "agent:build" "$(labels_of_issue 2)" "label applied"
hasnt "agent:plan" "$(labels_of_issue 2)" "previous queue label removed"

echo "T7 a label that quietly does not land"
FAKEGH_DROP_LABELS=agent:spec "$queue" move --issue 5 --to agent:spec >/dev/null 2>&1
check "exit 3" "$?" "3"

echo "T8 the human lane needs a reason"
"$queue" move --issue 4 --to human:triage >/dev/null 2>&1; check "exit 1" "$?" "1"
"$queue" park --issue 4 --to human:triage --reason "no artefact" >/dev/null 2>&1; check "exit 0" "$?" "0"
has "human:triage" "$(labels_of_issue 4)" "parked"

echo "T9 claim"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1 || bad "seed move" "gate refused a scope ticket"
out=$("$queue" claim --stage agent:spec 2>&1); check "exit 0" "$?" "0"
contains "claimed #2" "$out" "claimed the frontier item"
has "chew-test" "$(field 2 assignees)" "assigned to the runner"
out=$("$queue" claim --stage agent:spec 2>&1)
contains "nothing claimable" "$out" "second claim finds nothing"
# A foreign claim that lands on an already-claimed issue must be seen on the repeat
# path: injection only fires when a comment is posted, so seed it directly with jq,
# then re-claim and expect the loser to release the assignee and exit 1.
jq --argjson n 2 --argjson cid 2 --arg body "claim: other-agent" '
  (.issues[] | select(.number==$n)).comments += [{"id": $cid, "body": $body, "author": "other-agent"}]
  | .next_comment = 2
' "$FAKEGH_STATE" > "$FAKEGH_STATE.tmp" && mv "$FAKEGH_STATE.tmp" "$FAKEGH_STATE"
out=$("$queue" claim --stage agent:spec --issue 2 2>&1)
check "a repeat claim loses to a foreign claim" "$?" "1"
hasnt "chew-test" "$(field 2 assignees)" "the loser releases the assignee"

echo "T9c a repeat claim at the same rung posts no second comment"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
out=$(claim_clean "$queue" claim --stage agent:spec --issue 2 2>&1)
check "repeat claim exit" "$?" "0"
contains "claimed #2" "$out" "repeat claim names the issue"
check "one claim comment stays" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("claim:"))] | length' "$FAKEGH_STATE")" "1"
has "chew-test" "$(field 2 assignees)" "still assigned to the runner"
printf -- '---\ntopic: two-transports\nstatus: draft\nissue: 2\n---\n\n## Problem Statement\nx\n' \
  > .ai/specs/repeat.md
out=$(claim_clean "$queue" record --issue 2 --artefact .ai/specs/repeat.md 2>&1)
check "record after a repeat claim exit" "$?" "0"
out=$(claim_clean "$queue" claim --stage agent:spec --issue 2 --dry-run 2>&1)
check "dry repeat claim exit" "$?" "0"
contains "would claim #2" "$out" "dry repeat keeps the dry-run wording"
check "dry repeat posts nothing" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("claim:"))] | length' "$FAKEGH_STATE")" "1"
# A foreign claim already on the thread above ours: the repeat path re-reads the
# comments, sees the newest claim is not ours, releases the assignee, and refuses.
jq --argjson n 2 --argjson cid 3 --arg body "claim: other-agent" '
  (.issues[] | select(.number==$n)).comments += [{"id": $cid, "body": $body, "author": "other-agent"}]
  | .next_comment = 3
' "$FAKEGH_STATE" > "$FAKEGH_STATE.tmp" && mv "$FAKEGH_STATE.tmp" "$FAKEGH_STATE"
out=$("$queue" claim --stage agent:spec --issue 2 2>&1)
check "foreign claim above ours loses the repeat" "$?" "1"
hasnt "chew-test" "$(field 2 assignees)" "foreign claim above releases the assignee"

# A legacy claim line (claim: <login> <ts> <host>) is still ours: a repeat claim
# over it returns 0, posts no second comment, and keeps the assignee.
jq --argjson n 2 --argjson cid 5 --arg body $'claim: chew-test 2026-01-01T00:00:00Z otherhost\n\n- work: spec\n- harness: unknown\n- session: \n- started: 2026-01-01T00:00:00Z\n- host: otherhost' '
  (.issues[] | select(.number==$n)).comments = [{"id": $cid, "body": $body, "author": "chew-test"}]
  | (.issues[] | select(.number==$n)).assignees = ["chew-test"]
  | .next_comment = 5
' "$FAKEGH_STATE" > "$FAKEGH_STATE.tmp" && mv "$FAKEGH_STATE.tmp" "$FAKEGH_STATE"
out=$("$queue" claim --stage agent:spec --issue 2 2>&1)
check "legacy claim line is still ours" "$?" "0"
check "no second claim comment for legacy" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("claim:"))] | length' "$FAKEGH_STATE")" "1"
has "chew-test" "$(field 2 assignees)" "legacy claim keeps the assignee"
echo "T9b the claim comment carries harness and session"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
claim_clean "$queue" claim --stage agent:spec >/dev/null 2>&1
c=$(last_comment 2)
case "$c" in
  "claim: chew-test"$'\n'*) ok "first line is the anchor" ;;
  *) bad "first line is the anchor" "$c" ;;
esac
case "$c" in *"- work: spec"$'\n'*) ok "the rung's work is named" ;; *) bad "the rung's work is named" "$c" ;; esac
case "$c" in *"- harness: unknown"*) ok "no marker reads as unknown" ;; *) bad "no marker reads as unknown" "$c" ;; esac
case "$c" in *"- session:"*) bad "no session source omits the line" "$c" ;; *) ok "no session source omits the line" ;; esac
case "$c" in *"- started: 2"*) ok "started keeps the UTC stamp" ;; *) bad "started keeps the UTC stamp" "$c" ;; esac
case "$c" in *"
- host: "*) ok "host keeps the short hostname" ;; *) bad "host keeps the short hostname" "$c" ;; esac
probe_marker() { # $1 "VAR=value", $2 expected harness name, $3 issue number, rest more "VAR=value"
  local vars=("$1" "${@:4}")
  probe_claim "$3" "${vars[@]}"
  case "$(last_comment "$3")" in
    *"- harness: $2"*) ok "marker ${vars[*]} reads as $2" ;;
    *) bad "marker ${vars[*]} reads as $2" "$(last_comment "$3")" ;;
  esac
}
probe_marker "PI_CODING_AGENT=1" pi 1
unblock_3
probe_marker "AI_AGENT=pi" pi 3
probe_marker "CLAUDECODE=1" claude-code 4
probe_marker "OPENCODE=1" opencode 5
probe_marker "COPILOT_CLI=1" copilot-cli 6

echo "T9c flags win and the session falls back to PI_SESSION_ID"
newrepo; seed; "$queue" init >/dev/null
marker_on 1 '<!-- triage: probe -->'
"$queue" kind --issue 1 --to kind:feature >/dev/null 2>&1
"$queue" priority --issue 1 --to priority:normal >/dev/null 2>&1
"$queue" move --issue 1 --to agent:spec >/dev/null 2>&1
claim_clean PI_CODING_AGENT=1 "$queue" claim --stage agent:spec --issue 1 \
  --harness opencode --session mysess >/dev/null 2>&1
c=$(last_comment 1)
case "$c" in *"- harness: opencode"*) ok "the flag beats the env marker" ;; *) bad "the flag beats the env marker" "$c" ;; esac
case "$c" in *"- session: mysess"*) ok "the flag sets the session" ;; *) bad "the flag sets the session" "$c" ;; esac
"$queue" move --issue 5 --to agent:spec >/dev/null 2>&1
claim_clean PI_SESSION_ID=01a22b07-uuid "$queue" claim --stage agent:spec --issue 5 >/dev/null 2>&1
c=$(last_comment 5)
case "$c" in *"- session: 01a22b07-uuid"*) ok "PI_SESSION_ID fills the session" ;; *) bad "PI_SESSION_ID fills the session" "$c" ;; esac

echo "T9f the session falls back to OPENCODE_SESSION_ID"
newrepo; seed; "$queue" init >/dev/null
marker_on 1 '<!-- triage: probe -->'
"$queue" kind --issue 1 --to kind:feature >/dev/null 2>&1
"$queue" priority --issue 1 --to priority:normal >/dev/null 2>&1
"$queue" move --issue 1 --to agent:spec >/dev/null 2>&1
claim_clean OPENCODE=1 OPENCODE_SESSION_ID=ses-opencode-1 "$queue" claim --stage agent:spec --issue 1 >/dev/null 2>&1
c=$(last_comment 1)
case "$c" in *"- harness: opencode"*) ok "OPENCODE marker sets the harness" ;; *) bad "OPENCODE marker sets the harness" "$c" ;; esac
case "$c" in *"- session: ses-opencode-1"*) ok "OPENCODE_SESSION_ID fills the session" ;; *) bad "OPENCODE_SESSION_ID fills the session" "$c" ;; esac
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
claim_clean PI_SESSION_ID=pi-wins OPENCODE_SESSION_ID=ses-loses "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
c=$(last_comment 2)
case "$c" in *"- session: pi-wins"*) ok "PI_SESSION_ID beats OPENCODE_SESSION_ID" ;; *) bad "PI_SESSION_ID beats OPENCODE_SESSION_ID" "$c" ;; esac
"$queue" move --issue 5 --to agent:spec >/dev/null 2>&1
claim_clean PI_SESSION_ID=pi-loses OPENCODE_SESSION_ID=ses-loses "$queue" claim --stage agent:spec --issue 5 --session flag-wins >/dev/null 2>&1
c=$(last_comment 5)
case "$c" in *"- session: flag-wins"*) ok "the flag beats both env vars" ;; *) bad "the flag beats both env vars" "$c" ;; esac

echo "T9d the race check compares the first line, not the whole comment"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
FAKEGH_LOGIN=chew FAKEGH_INJECT_CLAIM=chew-test "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
check "a login that only prefixes ours is not ours" "$?" "1"
hasnt "chew" "$(field 2 assignees)" "the prefix collision releases the assignee"
"$queue" move --issue 5 --to agent:spec >/dev/null 2>&1
FAKEGH_INJECT_CLAIM=chew-test "$queue" claim --stage agent:spec --issue 5 >/dev/null 2>&1
check "our own login in the old single-line format is still ours" "$?" "0"

echo "T9e every rung names its own work"
newrepo; seed; "$queue" init >/dev/null
work_of() { # $1 stage, $2 issue, $3 expected work word
  python3 - "$FAKEGH_STATE" "$2" "$1" <<'PY'
import json, sys
p, n, lab = sys.argv[1], int(sys.argv[2]), sys.argv[3]
d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == n: i["labels"] = [lab]
json.dump(d, open(p, "w"), indent=1)
PY
  claim_clean "$queue" claim --stage "$1" --issue "$2" >/dev/null 2>&1
  case "$(last_comment "$2")" in
    *"- work: $3"$'\n'*) ok "$1 claims work $3" ;;
    *) bad "$1 claims work $3" "$(last_comment "$2")" ;;
  esac
}
work_of agent:spec 2 spec
printf -- '---\ntopic: planfive\nstatus: ready\ngate: passed\nissue: 5\n---\n\n## Problem Statement\nx\n' > .ai/specs/planfive.md
approval_on 5 .ai/specs/planfive.md
work_of agent:plan 5 plan
mkdir -p .ai/plans/2026-01-01-build3
printf -- '---\nissue: 3\n---\n\n# plan\n' > .ai/plans/2026-01-01-build3/00-index.md
(cd .ai/plans/2026-01-01-build3 && sha256sum 00-index.md > SEAL.sha256)
printf -- '---\ntopic: blocked-slice\nstatus: ready\ngate: passed\nissue: 3\n---\n\n## Problem Statement\nx\n' > .ai/specs/blocked-slice.md
marker_on 3 '<!-- spec: blocked-slice -->'
approval_on 3 .ai/specs/blocked-slice.md
work_of agent:build 3 build
work_of human:triage 4 triage
work_of human:info 6 info

echo "T10 verify"
newrepo; seed; "$queue" init >/dev/null
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == 4: i["labels"] = ["agent:spec"]
    if i["number"] == 5: i["labels"] = ["agent:build"]
    if i["number"] == 6: i["labels"] = ["agent:plan"]
json.dump(d, open(p, "w"), indent=1)
PY
out=$("$queue" verify 2>&1); check "verify exit 3" "$?" "3"
contains "V4 #5" "$out" "V4 flags a build with no plan"
contains "V2 #6" "$out" "V2 flags a closed issue still queued"
contains "V1 #1" "$out" "V1 flags an open issue with no queue label"
contains "V9 #4" "$out" "V9 flags agent:spec with nothing to write a spec from"

echo "T11 reconcile"
"$queue" reconcile >/dev/null 2>&1; check "exit 0" "$?" "0"
has "human:triage" "$(labels_of_issue 1)" "unlabelled issue routed to the human lane"
has "human:triage" "$(labels_of_issue 5)" "build with no plan demoted"
hasnt "agent:build" "$(labels_of_issue 5)" "agent:build removed"
check "closed issue stripped" "$(labels_of_issue 6)" ""
check "verify is clean again" "$("$queue" verify >/dev/null 2>&1; echo $?)" "0"

echo "T11b a ready spec is fine at agent:build (V5 must not fire)"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: t\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/t.md
mkdir -p .ai/plans/2026-01-01-x
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/00-index.md
(cd .ai/plans/2026-01-01-x && sha256sum 00-index.md > SEAL.sha256)
marker_on 2 '<!-- spec: t -->'
approval_on 2 .ai/specs/t.md
"$queue" move --issue 2 --to agent:build --plan .ai/plans/2026-01-01-x/00-index.md >/dev/null 2>&1
check "move to agent:build" "$?" "0"
out=$("$queue" verify 2>&1)
case "$out" in *"V5 #2"*) bad "V5 stays quiet at agent:build" "$out" ;; *) ok "V5 stays quiet at agent:build" ;; esac
case "$out" in *"V4 #2"*) bad "V4 accepts the sealed plan" "$out" ;; *) ok "V4 accepts the sealed plan" ;; esac

echo "T11c a ready spec on a closed issue is delivered work, not drift"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: t\nstatus: ready\ngate: passed\nissue: 6\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/done.md
out=$("$queue" verify 2>&1)
case "$out" in *"V5 #6"*) bad "no V5 for closed work" "$out" ;; *) ok "no V5 for closed work" ;; esac

echo "T12 migrate"
newrepo; seed
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
d["labels"] = [
  {"name": "ready-for-agent", "color": "C2E0C6", "description": ""},
  {"name": "planned", "color": "0052CC", "description": ""},
]
for i in d["issues"]:
    if i["number"] == 2: i["labels"] = ["ready-for-agent"]
    if i["number"] == 3: i["labels"] = ["planned"]
json.dump(d, open(p, "w"), indent=1)
PY
printf 'ready-for-agent->agent:plan\nplanned->agent:build\n' > "$tmp/map.txt"
"$queue" migrate --map "$tmp/map.txt" >/dev/null 2>&1; check "exit 0" "$?" "0"
has "agent:plan" "$(labels_of_issue 2)" "renamed to agent:plan"
has "agent:build" "$(labels_of_issue 3)" "renamed to agent:build"
check "old labels deleted" \
  "$(jq -r '[.labels[] | select(.name=="ready-for-agent" or .name=="planned")] | length' "$FAKEGH_STATE")" "0"

echo "T13 list hides blocked work"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
unblock_3
"$queue" move --issue 3 --to agent:spec >/dev/null 2>&1
block_3
out=$("$queue" list --stage agent:spec 2>&1)
contains "2	scope" "$out" "unblocked ticket listed"
case "$out" in *"3	"*) bad "blocked ticket hidden" "$out" ;; *) ok "blocked ticket hidden" ;; esac
contains '"number":2' "$("$queue" list --stage agent:spec --json 2>&1)" "list --json emits one object per row"

echo "T13b the page size is configurable, not hardcoded"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
unblock_3
"$queue" move --issue 3 --to agent:spec >/dev/null 2>&1
block_3
"$queue" move --issue 5 --to agent:spec >/dev/null 2>&1
check "two at the rung, #3 still blocked" "$("$queue" list --stage agent:spec | wc -l)" "2"
rm -f "$tmp/gh.log"; FAKEGH_LOG="$tmp/gh.log" QUEUE_MAX_ISSUES=7 "$queue" list --stage agent:spec >/dev/null
check "the page size reaches gh" "$(grep -c -- '--limit 7' "$tmp/gh.log")" "1"
rm -f "$tmp/gh.log"; FAKEGH_LOG="$tmp/gh.log" "$queue" verify >/dev/null 2>&1 || true
check "the default is 800" \
  "$([ "$(grep -c -- '--limit 800' "$tmp/gh.log")" -gt 0 ] && echo yes || echo no)" "yes"
check "no bare limit is left in the source" \
  "$(grep -c -h -- '--limit 800' "$here"/../work_queue/*.py | awk '{n += $1} END {print n + 0}')" "0"

echo "T13c a truncated page is announced"
newrepo; seed; "$queue" init >/dev/null
err=$(QUEUE_MAX_ISSUES=2 "$queue" verify 2>&1 >/dev/null)
contains "hit the page limit (2)" "$err" "warns instead of lying"
err=$("$queue" verify 2>&1 >/dev/null)
case "$err" in *"hit the page limit"*) bad "quiet under the limit" "$err" ;; *) ok "quiet under the limit" ;; esac

echo "T13e one listing per verify run"
newrepo; seed; "$queue" init >/dev/null
rm -f "$tmp/gh.log"; FAKEGH_LOG="$tmp/gh.log" "$queue" verify >/dev/null 2>&1 || true
check "a bounded number of issue listings" \
  "$([ "$(grep -c '^issue list' "$tmp/gh.log")" -le 2 ] && echo yes || echo no)" "yes"

echo "T13f batching changes cost, not meaning"
newrepo; seed; "$queue" init >/dev/null
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == 4: i["labels"] = ["agent:spec"]
    if i["number"] == 5: i["labels"] = ["agent:build"]
json.dump(d, open(p, "w"), indent=1)
PY
"$queue" verify > "$tmp/before.txt" 2>&1 || true
rm -f "$tmp/gh.log"; FAKEGH_LOG="$tmp/gh.log" "$queue" reconcile >/dev/null 2>&1
check "reconcile stays bounded" \
  "$([ "$(grep -c '^issue list' "$tmp/gh.log")" -le 2 ] && echo yes || echo no)" "yes"
"$queue" verify > "$tmp/after.txt" 2>&1 || true
contains "V4 #5" "$(cat "$tmp/before.txt")" "batching keeps the V4 finding"

echo "T13d the layout is configurable"
newrepo; seed; "$queue" init >/dev/null
mkdir -p docs/specs docs/plans/x
printf -- '---\ntopic: t\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > docs/specs/t.md
printf -- '---\nissue: 2\n---\n\n# plan\n' > docs/plans/x/INDEX.md
(cd docs/plans/x && sha256sum INDEX.md > SEAL.txt)
marker_on 2 '<!-- spec: t -->'
export QUEUE_SPECS_DIR=docs/specs QUEUE_PLANS_DIR=docs/plans QUEUE_PLAN_INDEX=INDEX.md QUEUE_SEAL_FILE=SEAL.txt
approval_on 2 docs/specs/t.md
"$queue" move --issue 2 --to agent:plan --spec docs/specs/t.md >/dev/null 2>&1
check "spec gate reads the configured dir" "$?" "0"
"$queue" move --issue 2 --to agent:build --plan docs/plans/x/INDEX.md >/dev/null 2>&1
check "plan gate reads the configured index and seal" "$?" "0"
"$queue" priority --issue 2 --to priority:normal >/dev/null 2>&1
out=$("$queue" verify 2>&1)
case "$out" in *"#2 "*) bad "no findings for #2 in the configured layout" "$out" ;; *) ok "no findings for #2 in the configured layout" ;; esac
unset QUEUE_SPECS_DIR QUEUE_PLANS_DIR QUEUE_PLAN_INDEX QUEUE_SEAL_FILE

echo "T14 dry run changes nothing"
newrepo; seed; "$queue" init >/dev/null
before=$(md5sum < "$FAKEGH_STATE")
"$queue" move --issue 2 --to agent:spec --dry-run >/dev/null 2>&1; check "exit 0" "$?" "0"
check "state untouched" "$(md5sum < "$FAKEGH_STATE")" "$before"

echo "T15 a move releases the claim"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
"$queue" claim --stage agent:spec >/dev/null 2>&1
has "chew-test" "$(field 2 assignees)" "claimed"
marker_on 2 '<!-- spec: two-transports -->'
printf -- '---\ntopic: t\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/t.md
approval_on 2 .ai/specs/t.md
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/t.md >/dev/null 2>&1
check "move exit 0" "$?" "0"
check "assignee released so the next rung is claimable" "$(field 2 assignees)" ""
out=$(claim_clean "$queue" claim --stage agent:plan 2>&1)
contains "claimed #2" "$out" "next rung can be claimed"

echo "T16 triage prints context and decides nothing"
newrepo; seed; "$queue" init >/dev/null
marker_on 4 '<!-- triage: route=agent:spec | reject=- -->'
out=$("$queue" triage --issue 4 2>&1); check "exit 0" "$?" "0"
contains "outcome/boundary: no" "$out" "reports missing scope material"
contains "last triage marker: <!-- triage:" "$out" "surfaces the marker"
before=$(md5sum < "$FAKEGH_STATE")
"$queue" triage --issue 4 >/dev/null 2>&1
check "triage mutates nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"

echo "T22 a directory with no repo exits 2"
newrepo; seed
out=$(FAKEGH_NO_REPO=1 "$queue" close --issue 2 --reason done 2>&1)
check "no repo exits 2" "$?" "2"
contains "no GitHub repo resolved" "$out" "the message names the cause"
check "nothing was closed" "$(field 2 state)" "OPEN"

echo "T22b a failed label read is refused, not empty"
newrepo; seed; "$queue" init >/dev/null
before=$(md5sum < "$FAKEGH_STATE")
out=$(FAKEGH_FAIL_READS=labels "$queue" kind --issue 4 --to kind:bug 2>&1); check "failed label read exits 2" "$?" "2"
contains "could not read the labels of #4" "$out" "the refusal names the unreadable read"
check "a failed read changes nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"

echo "T22c a failed comment count is refused, not zero"
newrepo; seed; "$queue" init >/dev/null
"$queue" kind --issue 4 --to kind:bug >/dev/null 2>&1
"$queue" priority --issue 4 --to priority:normal >/dev/null 2>&1
out=$(FAKEGH_FAIL_READS=comments "$queue" move --issue 4 --to agent:spec 2>&1); check "failed comment count exits 2" "$?" "2"
contains "could not read the comments on #4" "$out" "the refusal names the unreadable read"
hasnt "agent:spec" "$(labels_of_issue 4)" "no label landed on an unreadable issue"

echo "T22d a failed vocabulary listing is refused, not all-missing"
newrepo; seed; "$queue" init >/dev/null
out=$(FAKEGH_FAIL_READS=label-list "$queue" verify 2>&1); check "failed listing exits 3" "$?" "3"
contains "could not read the repo vocabulary" "$out" "one explicit row, not a V7 storm"
case "$out" in *"is missing from the repo"*) bad "no false missing-label rows" "$out" ;; *) ok "no false missing-label rows" ;; esac

echo "T17 close records the GitHub state reason"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
check "the seed ticket took a queue label" "$(labels_of_issue 2)" "kind:feature priority:normal agent:spec"
"$queue" close --issue 2 --reason done >/dev/null 2>&1
check "done exits 0" "$?" "0"
check "done records completed" "$(field 2 state_reason)" "completed"
check "done strips the queue label" "$(labels_of_issue 2)" "kind:feature priority:normal"
"$queue" close --issue 4 --reason wontfix --note "by design" >/dev/null 2>&1
check "wontfix exits 0" "$?" "0"
check "wontfix records not planned" "$(field 4 state_reason)" "not planned"
contains "by design" "$(last_comment 4)" "the note reaches the comment"
"$queue" close --issue 5 --reason dup --of 2 >/dev/null 2>&1
check "dup exits 0" "$?" "0"
check "dup records duplicate" "$(field 5 state_reason)" "duplicate"
contains "#2" "$(last_comment 5)" "the duplicate target is named"
"$queue" close --issue 3 --reason later >/dev/null 2>&1
check "an unknown reason is refused" "$?" "1"

echo "T18 a rejection leaves a file one concept wide"
newrepo; seed; "$queue" init >/dev/null
"$queue" close --issue 4 --reason wontfix --note "by design" >/dev/null 2>&1
check "wontfix exits 0" "$?" "0"
check "one file, named from the title" "$(ls .ai/out-of-scope | tr '\n' ' ')" "missing-label.md "
contains "#4" "$(cat .ai/out-of-scope/missing-label.md)" "the issue is recorded"
contains "by design" "$(cat .ai/out-of-scope/missing-label.md)" "the reason is recorded"
contains ".ai/out-of-scope/missing-label.md" "$(last_comment 4)" "the comment links the file"
"$queue" close --issue 5 --reason wontfix --concept missing-label --note "same idea" >/dev/null 2>&1
check "a second rejection exits 0" "$?" "0"
check "still one file" "$(ls .ai/out-of-scope | wc -l | tr -d ' ')" "1"
check "two issues recorded" "$(grep -c '^- #' .ai/out-of-scope/missing-label.md)" "2"
"$queue" close --issue 3 --reason dup --of 2 >/dev/null 2>&1
check "a duplicate writes no file" "$(ls .ai/out-of-scope | wc -l | tr -d ' ')" "1"
"$queue" close --issue 6 --reason wontfix --concept dry-run-only --note "x" --dry-run >/dev/null 2>&1
check "a dry run writes no file" "$(ls .ai/out-of-scope | wc -l | tr -d ' ')" "1"

echo "record-out-of-scope writes never lines"
newrepo; seed; "$queue" init >/dev/null
cat > .ai/specs/route-test.md <<'EOF'
---
topic: route-test
issue: 419
---

## Out of Scope

- OOS-1: never: Widget caching — cache stampedes users
- OOS-2: later: Widget caching — a ttl flag comes later
- OOS-3: some boundary for this spec only
EOF
out=$("$queue" record-out-of-scope --spec .ai/specs/route-test.md --dry-run 2>&1); check "writer dry run exits 0" "$?" "0"
check "writer dry run writes no file" "$(ls .ai/out-of-scope 2>/dev/null | wc -l | tr -d ' ')" "0"
"$queue" record-out-of-scope --spec .ai/specs/route-test.md >/dev/null 2>&1; check "writer exits 0" "$?" "0"
check "writer makes one concept file" "$(ls .ai/out-of-scope | tr '\n' ' ')" "widget-caching.md "
check "no ID in the concept slug" "$(ls .ai/out-of-scope | tr '\n' ' ')" "widget-caching.md "
contains "Rejected on" "$(cat .ai/out-of-scope/widget-caching.md)" "the file matches the rejection shape"
contains "- #419:" "$(cat .ai/out-of-scope/widget-caching.md)" "the entry cites the spec issue"
contains "cache stampedes users" "$(cat .ai/out-of-scope/widget-caching.md)" "the reason is recorded"
check "one entry only" "$(grep -c '^- #' .ai/out-of-scope/widget-caching.md)" "1"
"$queue" record-out-of-scope --spec .ai/specs/route-test.md >/dev/null 2>&1; check "writer repeat exits 0" "$?" "0"
check "repeat writes no duplicate" "$(grep -c '^- #' .ai/out-of-scope/widget-caching.md)" "1"
printf '%s\n' '---' 'topic: route-test-two' 'issue: 420' '---' '' '## Out of Scope' '' '- OOS-1: never: Widget Caching — a second reason' > .ai/specs/route-test-two.md
"$queue" record-out-of-scope --spec .ai/specs/route-test-two.md >/dev/null 2>&1; check "second spec exits 0" "$?" "0"
check "two specs share one file" "$(ls .ai/out-of-scope | wc -l | tr -d ' ')" "1"
check "two entries in the shared file" "$(grep -c '^- #' .ai/out-of-scope/widget-caching.md)" "2"
printf '%s\n' '---' 'topic: route-test-bad' 'issue: 421' '---' '' '## Out of Scope' '' '- OOS-1: never: Broken Concept' > .ai/specs/route-test-bad.md
out=$("$queue" record-out-of-scope --spec .ai/specs/route-test-bad.md 2>&1); check "malformed never exits 1" "$?" "1"
contains "malformed never:" "$out" "the refusal names the malformed bullet"
contains "OOS-<n>: never:" "$out" "the refusal names the OOS form"
check "malformed never writes no file" "$(ls .ai/out-of-scope | wc -l | tr -d ' ')" "1"
printf '%s\n' '---' 'topic: route-test-none' 'issue: none' '---' '' '## Out of Scope' '' '- OOS-1: never: Orphan Concept — no ticket owns it' > .ai/specs/route-test-none.md
"$queue" record-out-of-scope --spec .ai/specs/route-test-none.md >/dev/null 2>&1; check "issue none spec exits 0" "$?" "0"
contains "- route-test-none.md:" "$(cat .ai/out-of-scope/orphan-concept.md)" "issue none cites the file name"
printf '%s\n' '---' 'topic: route-test-old' 'issue: 422' '---' '' '## Out of Scope' '' '- never: Old Form Concept — a settled reason' > .ai/specs/route-test-old.md
out=$("$queue" record-out-of-scope --spec .ai/specs/route-test-old.md 2>&1); check "old form never exits 1" "$?" "1"
contains "OOS-<n>: never:" "$out" "the old form refusal names the OOS form"
check "old form never writes no file" "$(ls .ai/out-of-scope | wc -l | tr -d ' ')" "2"

echo "T19 deferred leaves a label that the icebox lists"
newrepo; seed; "$queue" init >/dev/null
"$queue" close --issue 4 --reason deferred --note "after the transports land" >/dev/null 2>&1
check "deferred exits 0" "$?" "0"
check "deferred records not planned" "$(field 4 state_reason)" "not planned"
check "only the deferred label remains" "$(labels_of_issue 4)" "deferred"
contains "after the transports land" "$(last_comment 4)" "the note reaches the comment"
out=$("$queue" verify 2>&1)
case "$out" in *"V8 #4"*) bad "deferred is inside the vocabulary" "$out" ;; *) ok "deferred is inside the vocabulary" ;; esac
contains "#4	bug: missing label" "$("$queue" icebox 2>&1)" "the icebox lists it"
"$queue" close --issue 4 --reason deferred --note "again" >/dev/null 2>&1
check "closing twice is not fatal" "$?" "0"
check "the icebox still has one line" "$("$queue" icebox 2>&1 | wc -l | tr -d ' ')" "1"
"$queue" close --issue 4 --reason done >/dev/null 2>&1
check "closing a deferred item as done clears the label" "$(labels_of_issue 4)" ""
check "the icebox drops it" "$("$queue" icebox 2>&1 | wc -l | tr -d ' ')" "0"
"$queue" move --issue 3 --to deferred >/dev/null 2>&1
check "deferred is not a move target" "$?" "1"

echo "T20 reopen returns the issue to human:triage in one step"
newrepo; seed; "$queue" init >/dev/null
"$queue" close --issue 4 --reason deferred --note "later" >/dev/null 2>&1
"$queue" reopen --issue 4 --reason "the transports landed" >/dev/null 2>&1
check "reopen exits 0" "$?" "0"
check "the issue is open again" "$(field 4 state)" "OPEN"
check "the deferred label is gone" "$(labels_of_issue 4)" "human:triage"
contains "the transports landed" "$(last_comment 4)" "the reason is recorded"
check "human:triage is claimable work" \
  "$("$queue" list --stage human:triage >/dev/null 2>&1; echo $?)" "0"
"$queue" close --issue 4 --reason done >/dev/null 2>&1
"$queue" reopen --issue 4 >/dev/null 2>&1
check "a reopen with no reason is refused" "$?" "1"
check "the refused reopen left it closed" "$(field 4 state)" "CLOSED"

echo "T21 promote drains the inbox and verify reports leftovers"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .ai/inbox
cat > .ai/inbox/2026-11-30-missing-label.md <<'INBOX'
---
status: local-only
captured: 2026-11-30
title: bug: missing label
---

## What
Issue 4 arrives with no headings.

## Where seen
- Task or step: plan task 3
- Command: `work-queue move --issue 4 --to agent:spec`
- Output: refused

## Why not now
Another branch owns issue 4.
INBOX
out=$("$queue" verify 2>&1); check "verify exits 3" "$?" "3"
contains "V10" "$out" "an unpromoted capture is drift"
"$queue" promote --file .ai/inbox/2026-11-30-missing-label.md --dry-run >/dev/null 2>&1
check "a dry run exits 0" "$?" "0"
check "a dry run creates no issue" "$(jq '.issues | length' "$FAKEGH_STATE")" "6"
out=$("$queue" verify 2>&1)
case "$out" in *"V10"*) ok "a dry run leaves the file unpromoted" ;; *) bad "a dry run leaves the file unpromoted" "$out" ;; esac
"$queue" promote --file .ai/inbox/2026-11-30-missing-label.md >/dev/null 2>&1
check "promote exits 0" "$?" "0"
check "the issue is parked" "$(labels_of_issue 20)" "human:triage"
check "the title came from the frontmatter" "$(field 20 title)" "bug: missing label"
contains "## What" "$(field 20 body)" "the body keeps its sections"
case "$(field 20 body)" in ---*) bad "the body drops the frontmatter" ;; *) ok "the body drops the frontmatter" ;; esac
check "the file names its issue" "$(grep -c '^issue: 20$' .ai/inbox/2026-11-30-missing-label.md)" "1"
check "the file is marked promoted" "$(grep -c '^status: promoted$' .ai/inbox/2026-11-30-missing-label.md)" "1"
out=$("$queue" verify 2>&1)
case "$out" in *"V10"*) bad "a promoted file is not drift" "$out" ;; *) ok "a promoted file is not drift" ;; esac
"$queue" promote --file .ai/inbox/2026-11-30-missing-label.md >/dev/null 2>&1
check "promoting twice is refused" "$?" "1"
"$queue" promote --file "$tmp/nothing-here.md" >/dev/null 2>&1
check "a missing file is refused" "$?" "1"

echo "T23 a failed draft can come back to agent:spec, but only a passed gate moves on"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
check "seed move" "$?" "0"
printf -- '---\ntopic: two-transports\nstatus: needs-triage\ngate: failed — scope fits one plan: nothing says how large this is\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/draft.md
"$queue" park --issue 2 --to human:triage --reason "gate failed: scope fits one plan" >/dev/null 2>&1
check "park exit" "$?" "0"
marker_on 2 '<!-- triage: route=agent:spec | reject=- -->
Routed to agent:spec: the scope was split.'
out=$("$queue" move --issue 2 --to agent:spec 2>&1); check "the draft route returns exit 0" "$?" "0"
contains "finish the draft" "$out" "the move names the draft it found"
has "agent:spec" "$(labels_of_issue 2)" "the label follows the return"
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/draft.md >/dev/null 2>&1
check "a draft cannot reach agent:plan" "$?" "1"
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: failed — scope fits one plan: nothing says how large this is\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/draft.md
out=$("$queue" move --issue 2 --to agent:plan --spec .ai/specs/draft.md 2>&1); check "a ready status under a failed gate is refused" "$?" "1"
contains "gate:" "$out" "the refusal quotes the recorded line"
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/draft.md
marker_on 2 '<!-- spec: two-transports -->'
approval_on 2 .ai/specs/draft.md
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/draft.md >/dev/null 2>&1
check "a passed gate still moves" "$?" "0"
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
check "a ready spec still blocks the return to agent:spec" "$?" "1"

rm .ai/specs/draft.md
printf -- '---\ntopic: two-transports\nstatus: draft\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/partial.md
"$queue" park --issue 2 --to human:triage --reason "the run stopped mid-draft" >/dev/null 2>&1
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
out=$(claim_clean "$queue" claim --stage agent:spec --issue 2 2>&1)
check "claim exit" "$?" "0"
contains "spec .ai/specs/partial.md" "$out" "claim points at the draft, not the ticket"
contains "status: draft" "$out" "claim shows what the draft's frontmatter says"

echo "T24 verify names a ready status sitting under a failed gate, and reconcile will not promote it"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: failed — user stories testable: no acceptance list\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/flipped.md
out=$("$queue" verify 2>&1); check "verify exits 3" "$?" "3"
contains "V11 #2" "$out" "the contradictory pair is drift"
out=$("$queue" reconcile 2>&1); check "reconcile exits 0" "$?" "0"
contains "records a failed gate" "$out" "reconcile says why it skipped the spec"
check "the label did not move" "$(labels_of_issue 2)" "kind:feature priority:normal agent:spec"

echo "T25 the kind axis records what the work is, and replaces the previous answer"
newrepo; seed; "$queue" init >/dev/null
"$queue" kind --issue 2 --to kind:bug >/dev/null 2>&1
check "kind exits 0" "$?" "0"
check "the bug kind is on the issue" "$(labels_of_issue 2)" "priority:normal kind:bug"
"$queue" kind --issue 2 --to kind:feature >/dev/null 2>&1
check "a second kind replaces the first" "$(labels_of_issue 2)" "priority:normal kind:feature"
"$queue" kind --issue 2 --to kind:intent >/dev/null 2>&1
check "the epic marker is not a queue kind" "$?" "1"
check "the refusal changed nothing" "$(labels_of_issue 2)" "priority:normal kind:feature"
"$queue" kind --issue 2 --to agent:spec >/dev/null 2>&1
check "a rung label is not a kind" "$?" "1"
out=$("$queue" kind --issue 2 --to kind:task 2>&1)
contains "#2 kind: task" "$out" "the setter says what it recorded"
"$queue" kind --issue 2 >/dev/null 2>&1
check "a target is required" "$?" "1"

echo "T26 a rung needs a recorded kind, and the refusal names the fix"
newrepo; seed; "$queue" init >/dev/null
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == 2: i["labels"] = []
json.dump(d, open(p, "w"), indent=1)
PY
out=$("$queue" move --issue 2 --to agent:spec 2>&1)
check "an untyped ticket cannot enter a rung" "$?" "1"
contains "work-queue kind --issue 2 --to kind:bug" "$out" "the refusal names the fix"
check "no queue label landed" "$(labels_of_issue 2)" ""
"$queue" kind --issue 2 --to kind:bug >/dev/null 2>&1
"$queue" priority --issue 2 --to priority:normal >/dev/null 2>&1
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
check "the typed ticket moves" "$?" "0"
has "agent:spec" "$(labels_of_issue 2)" "the rung label landed"
has "kind:bug" "$(labels_of_issue 2)" "the kind survives the move"
"$queue" park --issue 2 --to human:triage --reason "back to the human lane" >/dev/null 2>&1
check "a parked item keeps its kind" "$(labels_of_issue 2)" "kind:bug priority:normal human:triage"
"$queue" move --issue 4 --to human:info --reason "waiting on the reporter" >/dev/null 2>&1
check "the human lane needs no kind" "$?" "0"

echo "T27 verify reports queued work with no kind, and exempts epics and parked items"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
check "the typed ticket moves" "$?" "0"
check "a typed ticket is not drift" \
  "$("$queue" verify --json 2>&1 | grep -c '\"rule\":\"V12\"')" "0"
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == 2: i["labels"] = ["agent:spec"]
    if i["number"] == 1: i["labels"] = ["kind:epic"]
json.dump(d, open(p, "w"), indent=1)
PY
out=$("$queue" verify --json 2>&1)
check "the queue is reported as drift" "$?" "3"
contains '"rule":"V12","issue":"2"' "$out" "the missing kind is named"
case "$out" in *'"rule":"V12","issue":"1"'*) bad "an epic needs no item kind" "$out" ;; *) ok "an epic needs no item kind" ;; esac
"$queue" park --issue 2 --to human:triage --reason "not decided yet" >/dev/null 2>&1
check "a parked item may wait untyped" \
  "$("$queue" verify --json 2>&1 | grep -c '\"rule\":\"V12\"')" "0"
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == 6: i["labels"] = ["agent:spec"]
json.dump(d, open(p, "w"), indent=1)
PY
case "$("$queue" verify --json 2>&1)" in
  *'"rule":"V12","issue":"6"'*) bad "closed work is not drift" ;;
  *) ok "closed work is not drift" ;;
esac
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == 3: i["labels"] = ["agent:spec", "kind:bug", "kind:task"]
json.dump(d, open(p, "w"), indent=1)
PY
contains '"rule":"V6","issue":"3"' "$("$queue" verify --json 2>&1)" "two kinds are still one too many"

echo "T28 a promoted capture arrives with the kind it recorded"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .ai/inbox
cat > .ai/inbox/2026-12-01-flaky-claim.md <<'INBOX'
---
status: local-only
captured: 2026-12-01
title: claim loses the race on a cold cache
kind: bug
---

## What
The first claim against a cold cache is overwritten by the second runner.
INBOX
"$queue" promote --file .ai/inbox/2026-12-01-flaky-claim.md >/dev/null 2>&1
check "promote exits 0" "$?" "0"
has "kind:bug" "$(labels_of_issue 20)" "the kind reaches the new issue"
has "human:triage" "$(labels_of_issue 20)" "the capture still waits for a human"
contains "## What" "$(field 20 body)" "the body keeps its sections"
check "the issue count is seven" "$(jq '.issues | length' "$FAKEGH_STATE")" "7"
cat > .ai/inbox/2026-12-01-typo.md <<'INBOX'
---
status: local-only
captured: 2026-12-01
title: a typo in the kind
kind: bug-ish
---

## What
x
INBOX
out=$("$queue" promote --file .ai/inbox/2026-12-01-typo.md 2>&1)
check "an unknown kind is refused" "$?" "1"
contains "bug feature task" "$out" "the refusal lists the kinds that work"
check "no issue was created" "$(jq '.issues | length' "$FAKEGH_STATE")" "7"
check "the refused file is not marked promoted" "$(grep -c '^issue:' .ai/inbox/2026-12-01-typo.md)" "0"
cat > .ai/inbox/2026-12-01-untyped.md <<'INBOX'
---
status: local-only
captured: 2026-12-01
title: an untyped capture still promotes
---

## What
x
INBOX
"$queue" promote --file .ai/inbox/2026-12-01-untyped.md >/dev/null 2>&1
check "an untyped capture promotes" "$?" "0"
check "no kind is invented" "$(labels_of_issue 21)" "human:triage"

echo "T29 docs prints the vocabulary reference"
out=$("$queue" docs 2>&1); check "docs exits 0" "$?" "0"
contains '`agent:spec`' "$out" "the label table is printed"
contains 'kind:bug' "$out" "the kind labels are printed"
contains '## Edges' "$out" "the gate table is printed"
"$queue" docs --dry-run >/dev/null 2>&1
check "docs is read-only, so --dry-run changes nothing" "$?" "0"

echo "T29a a label create failure names the label, the invocation, the status and gh's stderr"
newrepo; seed
out=$(FAKEGH_FAIL_LABEL=agent:spec FAKEGH_FAIL_LABEL_TIMES=2 "$queue" init 2>&1); check "a failed label create exits 2" "$?" "2"
contains "could not create or update label 'agent:spec'" "$out" "the message names the label"
contains "gh label create" "$out" "the message names the invocation"
contains "exit status 4" "$out" "the message carries gh's exit status"
contains "HTTP 403: Resource not accessible" "$out" "the message carries gh's own stderr"

echo "T29b a probe that fails once is retried, and the first failure stays visible"
newrepo; seed
cat > "$tmp/bin/gh" <<SH
#!/usr/bin/env bash
if [ "\$1 \$2" = "auth status" ] && [ ! -f "$tmp/probe-tried" ]; then
  touch "$tmp/probe-tried"
  echo "dial tcp 140.82.121.6:443: i/o timeout" >&2
  exit 1
fi
exec python3 "$here/fake_gh.py" "\$@"
SH
chmod +x "$tmp/bin/gh"
out=$("$queue" init 2>&1); check "a probe that fails once then succeeds exits 0" "$?" "0"
contains "retrying after gh failed" "$out" "the retry is announced"
contains "dial tcp 140.82.121.6:443: i/o timeout" "$out" "the first failure stays visible"
printf '#!/usr/bin/env bash\nexec python3 "%s" "$@"\n' "$here/fake_gh.py" > "$tmp/bin/gh"
chmod +x "$tmp/bin/gh"

echo "T29c a probe that fails twice exits 2 with both failures on stderr"
newrepo; seed
cat > "$tmp/bin/gh" <<SH
#!/usr/bin/env bash
if [ "\$1 \$2" = "auth status" ]; then
  echo "dial tcp 140.82.121.6:443: i/o timeout" >&2
  exit 1
fi
exec python3 "$here/fake_gh.py" "\$@"
SH
chmod +x "$tmp/bin/gh"
out=$("$queue" init 2>&1); check "a probe that always fails exits 2" "$?" "2"
contains "retrying after gh failed" "$out" "the retry is announced"
contains "gh auth status did not succeed" "$out" "the final message names what was attempted"
contains "exit status 1" "$out" "the final message carries gh's exit status"
check "the first failure is still on stderr" "$(printf '%s\n' "$out" | grep -c 'i/o timeout')" "2"
printf '#!/usr/bin/env bash\nexec python3 "%s" "$@"\n' "$here/fake_gh.py" > "$tmp/bin/gh"
chmod +x "$tmp/bin/gh"

echo "T29d a label create that fails once is retried, and the warning survives success"
newrepo; seed
out=$(FAKEGH_FAIL_LABEL=agent:spec FAKEGH_FAIL_LABEL_TIMES=1 "$queue" init 2>&1)
check "a label create that fails once exits 0" "$?" "0"
contains "retrying after gh failed" "$out" "the retry is announced"
contains "agent:spec" "$out" "the warning names the label being retried"
check "all vocabulary labels landed" "$(jq '.labels | length' "$FAKEGH_STATE")" "$vocab_count"

echo "T29e the account read reports gh's words when it fails"
newrepo; seed
cat > "$tmp/bin/gh" <<SH
#!/usr/bin/env bash
if [ "\$1 \$2" = "api user" ]; then echo "Bad credentials" >&2; exit 1; fi
exec python3 "$here/fake_gh.py" "\$@"
SH
chmod +x "$tmp/bin/gh"
out=$("$queue" claim --stage agent:plan --issue 2 2>&1)
check "a failed account read exits 2" "$?" "2"
contains "cannot determine the logged-in account" "$out" "the message names what was attempted"
contains "gh api user" "$out" "the message names the invocation"
contains "Bad credentials" "$out" "the message carries gh's own stderr"
printf '#!/usr/bin/env bash\nexec python3 "%s" "$@"\n' "$here/fake_gh.py" > "$tmp/bin/gh"
chmod +x "$tmp/bin/gh"

echo "T29f a label create that fails twice exits 2 with both failures on stderr"
newrepo; seed
out=$(FAKEGH_FAIL_LABEL=agent:spec FAKEGH_FAIL_LABEL_TIMES=2 "$queue" init 2>&1)
check "a label create that always fails exits 2" "$?" "2"
contains "retrying after gh failed" "$out" "the retry is announced"
check "the failure is reported twice" "$(printf '%s\n' "$out" | grep -c 'HTTP 403')" "2"

echo "T30 the seal check uses whichever sha tool the machine has"
newrepo; seed; "$queue" init >/dev/null
"$queue" kind --issue 2 --to kind:feature >/dev/null 2>&1
printf -- '---\ntopic: t\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/t.md
marker_on 2 '<!-- spec: t -->'
approval_on 2 .ai/specs/t.md
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/t.md >/dev/null 2>&1
mkdir -p .ai/plans/2026-02-02-y
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-02-02-y/00-index.md
(cd .ai/plans/2026-02-02-y && sha256sum 00-index.md > SEAL.sha256)
if command -v shasum >/dev/null 2>&1; then
  QUEUE_SEAL_TOOL='shasum -a 256' "$queue" move --issue 2 --to agent:build \
    --plan .ai/plans/2026-02-02-y/00-index.md >/dev/null 2>&1
  check "the macOS spelling verifies a good seal" "$?" "0"
else
  ok "this machine has no shasum, so the macOS spelling is skipped"
fi
out=$(QUEUE_SEAL_TOOL='definitely-not-a-sha-tool' "$queue" move --issue 2 --to agent:build \
  --plan .ai/plans/2026-02-02-y/00-index.md 2>&1)
check "a seal tool that is not installed refuses" "$?" "1"
contains "definitely-not-a-sha-tool" "$out" "the refusal names the tool it could not run"
printf 'deadbeef\n' >> .ai/plans/2026-02-02-y/00-index.md
QUEUE_SEAL_TOOL='sha256sum' "$queue" move --issue 2 --to agent:build \
  --plan .ai/plans/2026-02-02-y/00-index.md >/dev/null 2>&1
check "a broken seal is still refused" "$?" "1"

echo "T31 a claim names the file it already has"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
c=$(last_comment 2)
case "$c" in
  *"- artefact:"*) bad "no artefact bullet when no file exists" "$c" ;;
  *) ok "no artefact bullet when no file exists" ;;
esac

newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
printf -- '---\ntopic: two-transports\nstatus: draft\nissue: 2\n---\n\n## Problem Statement\nx\n' \
  > .ai/specs/partial.md
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
c=$(last_comment 2)
case "$c" in
  *"- artefact: .ai/specs/partial.md"$'\n'*) ok "a draft on disk is named in the claim" ;;
  *) bad "a draft on disk is named in the claim" "$c" ;;
esac
case "$c" in
  *"- work: spec"$'\n'"- artefact: .ai/specs/partial.md"*) ok "the bullet sits under the work line" ;;
  *) bad "the bullet sits under the work line" "$c" ;;
esac
case "$c" in
  *"- harness:"*) ok "the rest of the comment is unchanged" ;;
  *) bad "the rest of the comment is unchanged" "$c" ;;
esac

newrepo; seed; "$queue" init >/dev/null
mkdir -p .ai/plans/2026-01-01-x
printf -- '---\nissue: 5\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/00-index.md
(cd .ai/plans/2026-01-01-x && sha256sum 00-index.md > SEAL.sha256)
printf -- '---\ntopic: built\nstatus: ready\ngate: passed\nissue: 5\n---\n\n## Problem Statement\nx\n' > .ai/specs/built.md
marker_on 5 '<!-- spec: built -->'
approval_on 5 .ai/specs/built.md
jq '(.issues[] | select(.number==5) | .labels) += ["agent:build"]' \
  "$FAKEGH_STATE" > "$FAKEGH_STATE.tmp" && mv "$FAKEGH_STATE.tmp" "$FAKEGH_STATE"
claim_clean "$queue" claim --stage agent:build --issue 5 >/dev/null 2>&1
c=$(last_comment 5)
case "$c" in
  *"- artefact: .ai/plans/2026-01-01-x/00-index.md"$'\n'*) ok "a build claim names the plan index" ;;
  *) bad "a build claim names the plan index" "$c" ;;
esac

echo "T32 the fake gh lists a comment with its id and author, and edits one by id"
newrepo; seed
"$queue" park --issue 4 --to human:triage --reason "no artefact" >/dev/null 2>&1
json=$(gh api "repos/o/r/issues/4/comments?per_page=100" 2>&1)
check "the endpoint answers" "$?" "0"
check "one comment" "$(printf '%s' "$json" | jq 'length')" "1"
check "it carries an id" "$(printf '%s' "$json" | jq -r '.[0].id | type')" "number"
check "it carries the author" "$(printf '%s' "$json" | jq -r '.[0].user.login')" "chew-test"
id=$(printf '%s' "$json" | jq -r '.[0].id')
gh api -X PATCH "repos/o/r/issues/comments/$id" -f "body=rewritten" >/dev/null 2>&1
check "the patch exits 0" "$?" "0"
check "the body was replaced" \
  "$(jq -r --argjson i "$id" '[.issues[].comments[] | select(.id==$i)][0].body' "$FAKEGH_STATE")" \
  "rewritten"
check "the read-back names the new body" \
  "$(gh api "repos/o/r/issues/comments/$id" -q .body 2>&1)" "rewritten"
check "a patch keeps the author" \
  "$(gh api "repos/o/r/issues/comments/$id" -q .user.login 2>&1)" "chew-test"

echo "T33 record writes the artefact line into the claim comment"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
printf -- '---\ntopic: two-transports\nstatus: draft\nissue: 2\n---\n\n## Problem Statement\nx\n' \
  > .ai/specs/two-transports-design.md
out=$("$queue" record --issue 2 --artefact .ai/specs/two-transports-design.md 2>&1)
check "record exit" "$?" "0"
contains "recorded .ai/specs/two-transports-design.md on #2" "$out" "the command says what it did"
c=$(last_comment 2)
case "$c" in
  *"- artefact: .ai/specs/two-transports-design.md"$'\n'*) ok "the bullet landed under the work line" ;;
  *) bad "the bullet landed under the work line" "$c" ;;
esac
check "the first line is untouched" "$(printf "%s\n" "$c" | head -1)" "claim: chew-test"

printf -- '---\ntopic: second\nstatus: draft\nissue: 2\n---\n\n## Problem Statement\ny\n' \
  > .ai/specs/second-design.md
"$queue" record --issue 2 --artefact .ai/specs/second-design.md >/dev/null 2>&1
c=$(last_comment 2)
check "a second run leaves one artefact line" "$(printf '%s\n' "$c" | grep -c '^- artefact: ')" "1"
contains "- artefact: .ai/specs/second-design.md" "$c" "the line holds the latest path"

printf -- '---\nissue: 3\n---\n\nx\n' > .ai/specs/other.md
before=$(last_comment 2)
out=$("$queue" record --issue 2 --artefact .ai/specs/other.md 2>&1)
check "a file for another issue is refused" "$?" "1"
contains "names issue 3, not #2" "$out" "the refusal names both issues"
check "the refused call changed nothing" "$(last_comment 2)" "$before"

out=$("$queue" record --issue 2 --artefact .ai/specs/missing.md 2>&1)
check "a missing file is refused" "$?" "1"
contains "no such file: .ai/specs/missing.md" "$out" "the refusal names the path"

jq '(.issues[] | select(.number==2) | .labels) = ["kind:feature","agent:plan"]' \
  "$FAKEGH_STATE" > "$FAKEGH_STATE.tmp" && mv "$FAKEGH_STATE.tmp" "$FAKEGH_STATE"
out=$("$queue" record --issue 2 --artefact .ai/specs/second-design.md 2>&1)
check "a claim for another rung is refused" "$?" "1"
contains "the claim on #2 is for spec" "$out" "the refusal names the rung the claim was made at"

newrepo; seed; "$queue" init >/dev/null
printf -- '---\nissue: 3\n---\n\nx\n' > .ai/specs/noqueue.md
out=$("$queue" record --issue 3 --artefact .ai/specs/noqueue.md 2>&1)
check "an issue with no queue label is refused" "$?" "1"
contains "carries no queue label" "$out" "the refusal says why"

newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
printf -- '---\nissue: 2\n---\n\nx\n' > .ai/specs/noclaim.md
out=$("$queue" record --issue 2 --artefact .ai/specs/noclaim.md 2>&1)
check "an unclaimed issue is refused" "$?" "1"
contains "no claim comment by chew-test on #2" "$out" "the refusal names the missing claim"

claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
cp "$FAKEGH_STATE" "$tmp/before.json"
out=$(claim_clean "$queue" record --issue 2 --artefact .ai/specs/noclaim.md --dry-run 2>&1)
check "dry run exit" "$?" "0"
contains "would record" "$out" "dry run says what it would do"
cmp -s "$tmp/before.json" "$FAKEGH_STATE" && ok "dry run wrote nothing" || bad "dry run wrote nothing"

contains "record --issue N --artefact PATH" "$("$queue" --help 2>&1)" "the help lists the command"

abs_path="$PWD/.ai/specs/noclaim.md"
"$queue" record --issue 2 --artefact "$abs_path" >/dev/null 2>&1
c=$(last_comment 2)
case "$c" in
  *"- artefact: .ai/specs/noclaim.md"$'\n'*) ok "an absolute path is stored relative" ;;
  *) bad "an absolute path is stored relative" "$c" ;;
esac

echo "T34 the reference names the artefact field and the record command"
out=$("$queue" docs 2>&1); check "docs exit" "$?" "0"
contains "work-queue record --issue" "$out" "the reference names record"
contains "- artefact:" "$out" "the reference lists the comment field"
check "the version moved with the new command" "$("$queue" --version)" "$(PYTHONPATH="$here/.." python3 -c 'from work_queue import __version__; print(__version__)')"

aipath="$here/../../ai-path/bin/ai-path"

echo "T35 the artefact directories come from .ai-paths"
newrepo; seed; "$queue" init >/dev/null
printf 'specs = docs/ai/specs\nout-of-scope = docs/ai/rejects\n' > .ai-paths
"$queue" close --issue 4 --reason wontfix --note "by design" >/dev/null 2>&1
check "wontfix exits 0" "$?" "0"
check "the rejection lands in the configured dir" "$(ls docs/ai/rejects | tr '\n' ' ')" "missing-label.md "
contains "docs/ai/rejects/missing-label.md" "$(last_comment 4)" "the comment names the configured path"
[ -d .ai/out-of-scope ] && bad "the default dir stayed empty" || ok "the default dir stayed empty"

echo "T36 ai-path and work-queue resolve the same directory"
newrepo; seed; "$queue" init >/dev/null
git init -q .
printf 'specs = docs/ai/specs\n' > .ai-paths
mkdir -p docs/ai/specs
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n' \
  > docs/ai/specs/2026-12-06-two-transports-design.md
from_ai_path=$("$aipath" env 2>/dev/null | sed -n 's/^QUEUE_SPECS_DIR=//p')
from_queue=$(PATH="$(dirname "$aipath"):$PATH" PYTHONPATH="$here/.." python3 -c 'from work_queue import artefacts; print(artefacts.resolved("specs", ".ai/specs"))')
check "both agree on the specs directory" "$from_ai_path" "$from_queue"
found=$(PYTHONPATH="$here/.." python3 -c 'from work_queue import artefacts; print(artefacts.spec_path_for(2))')
check "the configured dir is where a spec is found" "$found" \
  "$tmp/work/docs/ai/specs/2026-12-06-two-transports-design.md"

echo "T37 create files an issue with a kind and a rung in one call"
newrepo; seed; "$queue" init >/dev/null
printf '## What\n\nx\n' > body.md
out=$("$queue" create --title "bug: one" --body-file body.md --kind kind:bug --park human:triage 2>&1)
check "create exit" "$?" "0"
contains "#20" "$out" "prints the new number"
check "the body landed" "$(jq -r '.issues[] | select(.number==20) | .body' "$FAKEGH_STATE" | grep -c '## What')" "1"
check "the title landed" "$(field 20 title)" "bug: one"
has "human:triage" "$(labels_of_issue 20)" "the rung was applied"
has "kind:bug" "$(labels_of_issue 20)" "the kind was applied"

echo "T37b create refuses a body it cannot post"
newrepo; seed; "$queue" init >/dev/null
printf '## What\n\nx\n' > body.md
"$queue" create --title t --body-file nope.md >/dev/null 2>&1; check "missing file exits 1" "$?" "1"
: > empty.md
"$queue" create --title t --body-file empty.md >/dev/null 2>&1; check "empty file exits 1" "$?" "1"
printf '  \n\t\n' > blank.md
"$queue" create --title t --body-file blank.md >/dev/null 2>&1; check "blank file exits 1" "$?" "1"
printf 'no heading here\n' > plain.md
"$queue" create --title t --body-file plain.md >/dev/null 2>&1; check "headingless body exits 1" "$?" "1"
"$queue" create --title t >/dev/null 2>&1; check "no body-file exits 1" "$?" "1"
check "nothing was created" "$(jq '[.issues[] | select(.number >= 20)] | length' "$FAKEGH_STATE")" "0"

echo "T37c a create that lands in the queue needs a kind"
newrepo; seed; "$queue" init >/dev/null
printf '## What\n\nx\n' > body.md
"$queue" create --title t --body-file body.md --park human:triage >/dev/null 2>&1; check "park without kind exits 1" "$?" "1"
"$queue" create --title t --body-file body.md --kind kind:nope --park human:triage >/dev/null 2>&1; check "unknown kind exits 1" "$?" "1"
"$queue" create --title t --body-file body.md --label agent:spec >/dev/null 2>&1; check "a rung label without kind exits 1" "$?" "1"
"$queue" create --title t --body-file body.md --park >/dev/null 2>&1; check "bare park exits 1" "$?" "1"
check "still nothing created" "$(jq '[.issues[] | select(.number >= 20)] | length' "$FAKEGH_STATE")" "0"
FAKEGH_NO_REPO=1 "$queue" create --title t --body-file body.md >/dev/null 2>&1; check "no repo exits 2" "$?" "2"

echo "T37d a label that did not land is reported, and dry run writes nothing"
newrepo; seed; "$queue" init >/dev/null
printf '## What\n\nx\n' > body.md
FAKEGH_DROP_LABELS=kind:bug "$queue" create --title t --body-file body.md --kind kind:bug --park human:triage >/dev/null 2>&1
check "a dropped label exits 3" "$?" "3"
newrepo; seed; "$queue" init >/dev/null
printf '## What\n\nx\n' > body.md
before=$(md5sum < "$FAKEGH_STATE")
"$queue" create --title t --body-file body.md --kind kind:bug --park human:triage --dry-run >/dev/null 2>&1
check "dry run exits 0" "$?" "0"
check "dry run changes nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"

echo "T37e a repeated create is refused and names the open issue"
newrepo; seed; "$queue" init >/dev/null
printf '## What\n\nx\n' > body.md
"$queue" create --title "bug: repeated" --body-file body.md --kind kind:bug --park human:triage >/dev/null 2>&1
before=$(jq '.issues | length' "$FAKEGH_STATE")
out=$("$queue" create --title "bug: repeated" --body-file body.md --kind kind:bug --park human:triage 2>&1)
check "the repeat exits 1" "$?" "1"
contains "#20" "$out" "the refusal names the existing issue"
contains "https://github.com/o/r/issues/20" "$out" "the refusal names the existing URL"
contains "--allow-duplicate" "$out" "the refusal says how to override"
check "the open issue count is unchanged" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"

echo "T37f case and spacing do not make a new title"
newrepo; seed; "$queue" init >/dev/null
printf '## What\n\nx\n' > body.md
out=$("$queue" create --title "BUG:   missing    label" --body-file body.md --park human:question 2>&1)
check "a case and space variant exits 1" "$?" "1"
contains "#4" "$out" "the refusal names the seeded open issue"

echo "T37g --allow-duplicate skips only the title check"
newrepo; seed; "$queue" init >/dev/null
printf '## What\n\nx\n' > body.md
out=$("$queue" create --title "bug: missing label" --body-file body.md --kind kind:bug --park human:triage --allow-duplicate 2>&1)
check "the override exits 0" "$?" "0"
contains "#20" "$out" "the override prints the new number"
check "exactly one issue was added" "$(jq '[.issues[] | select(.number >= 20)] | length' "$FAKEGH_STATE")" "1"
"$queue" create --title "bug: missing label" --body-file body.md --kind kind:nope --park human:triage --allow-duplicate >/dev/null 2>&1
check "an unknown kind still exits 1 under the override" "$?" "1"

echo "T37h a closed issue with the same title does not block"
newrepo; seed; "$queue" init >/dev/null
printf '## What\n\nx\n' > body.md
"$queue" create --title "closed but queued" --body-file body.md --park human:question >/dev/null 2>&1
check "a closed title still creates" "$?" "0"

echo "T37i a failed open-issue read stops the create"
newrepo; seed; "$queue" init >/dev/null
printf '## What\n\nx\n' > body.md
before=$(jq '.issues | length' "$FAKEGH_STATE")
out=$(FAKEGH_FAIL_READS=issue-list "$queue" create --title "bug: blind" --body-file body.md --park human:question 2>&1)
check "a failed list exits 2" "$?" "2"
contains "could not list the open issues" "$out" "the refusal names the failed read"
check "nothing was created" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"

echo "T37j a dry run over a duplicate is refused and writes nothing"
newrepo; seed; "$queue" init >/dev/null
printf '## What\n\nx\n' > body.md
before=$(md5sum < "$FAKEGH_STATE")
out=$("$queue" create --title "bug: missing label" --body-file body.md --park human:question --dry-run 2>&1)
check "a duplicate dry run exits 1" "$?" "1"
contains "#4" "$out" "the dry run names the existing issue"
check "the dry run wrote nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"
case "$out" in *"would: gh issue create"*) bad "the dry run prints no create line" "$out" ;; *) ok "the dry run prints no create line" ;; esac

echo "T37k the help and the reference name the override"
line=$("$queue" --help 2>&1 | grep "  create ")
contains "--allow-duplicate" "$line" "the create usage line names the override"
contains "--allow-duplicate" "$("$queue" docs 2>&1)" "the reference names the override"

echo "T38 promote files a capture through the shared create"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .ai/inbox
printf -- '---\ntitle: bug: from inbox\ncaptured: 2026-01-01\nkind: bug\nstatus: local-only\n---\n\n## What\n\nx\n' > .ai/inbox/2026-01-01-x.md
out=$("$queue" promote --file .ai/inbox/2026-01-01-x.md 2>&1); check "promote exit" "$?" "0"
contains "#20" "$out" "promote prints the number"
contains "promoted from" "$out" "promote prints where it came from"
has "human:triage" "$(labels_of_issue 20)" "promoted into triage"
has "kind:bug" "$(labels_of_issue 20)" "the inbox kind survived"
contains "issue: 20" "$(cat .ai/inbox/2026-01-01-x.md)" "the file records the issue"
contains "status: promoted" "$(cat .ai/inbox/2026-01-01-x.md)" "the file records the new status"
check "the frontmatter stayed out of the body" "$(jq -r '.issues[] | select(.number==20) | .body' "$FAKEGH_STATE" | grep -c '^captured:')" "0"

echo "T38b promote refuses what it refused before"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .ai/inbox
printf -- '---\ntitle: already\ncaptured: 2026-01-01\nissue: 3\n---\n\nx\n' > .ai/inbox/done.md
"$queue" promote --file .ai/inbox/done.md >/dev/null 2>&1; check "a promoted file is refused" "$?" "1"
printf -- '---\ntitle: bad kind\ncaptured: 2026-01-01\nkind: nope\n---\n\nx\n' > .ai/inbox/badkind.md
"$queue" promote --file .ai/inbox/badkind.md >/dev/null 2>&1; check "an unknown kind is refused" "$?" "1"
printf -- '# no frontmatter\n' > .ai/inbox/plain.md
"$queue" promote --file .ai/inbox/plain.md >/dev/null 2>&1; check "a plain note is refused" "$?" "1"
check "nothing was created" "$(jq '[.issues[] | select(.number >= 20)] | length' "$FAKEGH_STATE")" "0"

echo "T39 comment posts a marker that carries text"
newrepo; seed; "$queue" init >/dev/null
printf '<!-- triage: route=agent:spec -->\n\nRoute: agent:spec\n' > m.md
"$queue" comment --issue 4 --body-file m.md --marker triage >/dev/null 2>&1; check "marker comment exits 0" "$?" "0"
contains "<!-- triage:" "$(last_comment 4)" "the marker landed"
contains "Route: agent:spec" "$(last_comment 4)" "the visible text landed with it"

echo "T39b a marker alone is refused"
newrepo; seed; "$queue" init >/dev/null
printf '<!-- triage: nope -->\n\n   \n' > alone.md
"$queue" comment --issue 5 --body-file alone.md --marker triage >/dev/null 2>&1
check "marker-only body exits 1" "$?" "1"
check "nothing was posted" "$(jq -r '.issues[] | select(.number==5) | .comments | length' "$FAKEGH_STATE")" "0"
printf '<!-- triage: nope -->\n\n' > alone2.md
"$queue" comment --issue 6 --body-file alone2.md --marker triage >/dev/null 2>&1
check "a marker with no text after it exits 1" "$?" "1"

echo "T39c one triage marker per issue, and a spec may be revised"
newrepo; seed; "$queue" init >/dev/null
printf '<!-- triage: route=agent:spec -->\n\nRoute: agent:spec\n' > t.md
"$queue" comment --issue 5 --body-file t.md --marker triage >/dev/null 2>&1; check "first triage marker exits 0" "$?" "0"
"$queue" comment --issue 5 --body-file t.md --marker triage >/dev/null 2>&1; check "second triage marker exits 1" "$?" "1"
check "one triage marker stays" "$(jq -r '.issues[] | select(.number==5) | [.comments[] | select(.body | startswith("<!-- triage:"))] | length' "$FAKEGH_STATE")" "1"
printf '<!-- spec: one -->\n\n## Problem Statement\nx\n' > s1.md
printf '<!-- spec: one -->\n\n## Problem Statement\nchanged\n' > s2.md
"$queue" comment --issue 5 --body-file s1.md --marker spec >/dev/null 2>&1; check "a spec marker exits 0" "$?" "0"
"$queue" comment --issue 5 --body-file s2.md --marker spec >/dev/null 2>&1; check "a revised spec marker is allowed" "$?" "0"
check "two spec markers are on the thread" "$(jq -r '.issues[] | select(.number==5) | [.comments[] | select(.body | startswith("<!-- spec:"))] | length' "$FAKEGH_STATE")" "2"

echo "T39d a plain comment repeats and carries no marker"
newrepo; seed; "$queue" init >/dev/null
printf '## Intent revision 1\n\nbody\n' > r.md
"$queue" comment --issue 1 --body-file r.md >/dev/null 2>&1; check "plain comment exits 0" "$?" "0"
"$queue" comment --issue 1 --body-file r.md >/dev/null 2>&1; check "plain comment repeats" "$?" "0"
check "both revisions are on the thread" "$(jq -r '.issues[] | select(.number==1) | .comments | length' "$FAKEGH_STATE")" "2"

echo "T39e comment refuses an empty file, reports a lost write, and dry run writes nothing"
newrepo; seed; "$queue" init >/dev/null
: > empty.md
"$queue" comment --issue 4 --body-file empty.md >/dev/null 2>&1; check "empty file exits 1" "$?" "1"
"$queue" comment --issue 4 --body-file empty.md --marker >/dev/null 2>&1; check "a bare marker flag exits 1" "$?" "1"
printf '<!-- spec: x -->\n\n## Problem Statement\nx\n' > s.md
FAKEGH_DROP_COMMENTS=1 "$queue" comment --issue 4 --body-file s.md --marker spec >/dev/null 2>&1
check "a dropped comment exits 3" "$?" "3"
newrepo; seed; "$queue" init >/dev/null
printf '## Intent revision 1\n\nbody\n' > r.md
before=$(md5sum < "$FAKEGH_STATE")
dry_output=$("$queue" comment --issue 1 --body-file r.md --dry-run 2>/dev/null); check "dry run exits 0" "$?" "0"
hasnt "commented on" "$dry_output" "dry run does not claim a comment"
check "dry run writes nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"

echo "T40 edit-body rewrites an issue body and reads it back"
newrepo; seed; "$queue" init >/dev/null
printf '# Epic\n\n## Slices\n\n- #20\n' > epic.md
"$queue" edit-body --issue 1 --body-file epic.md >/dev/null 2>&1; check "edit-body exits 0" "$?" "0"
contains "## Slices" "$(field 1 body)" "the body was replaced"
contains "#20" "$(field 1 body)" "the new content is there"

echo "T40b edit-body refuses an empty or headingless body"
newrepo; seed; "$queue" init >/dev/null
: > empty.md
"$queue" edit-body --issue 1 --body-file empty.md >/dev/null 2>&1; check "empty file exits 1" "$?" "1"
printf 'plain text, no heading\n' > plain.md
"$queue" edit-body --issue 1 --body-file plain.md >/dev/null 2>&1; check "no heading exits 1" "$?" "1"
"$queue" edit-body --body-file plain.md >/dev/null 2>&1; check "no issue exits 1" "$?" "1"
contains "## Intent" "$(field 1 body)" "the body did not change"

echo "T40c a write that does not land exits 3"
newrepo; seed; "$queue" init >/dev/null
printf '# Epic\n\n## Slices\n' > epic.md
FAKEGH_DROP_BODY=1 "$queue" edit-body --issue 1 --body-file epic.md >/dev/null 2>&1
check "a lost write exits 3" "$?" "3"

echo "T40d edit-body exits 2 with no tracker"
newrepo; seed; mkdir -p .ai/specs
printf '# Epic\n\n## Slices\n' > epic.md
FAKEGH_NO_REPO=1 "$queue" edit-body --issue 1 --body-file epic.md >/dev/null 2>&1
check "no repo exits 2" "$?" "2"

echo "T40e dry run writes nothing"
newrepo; seed; "$queue" init >/dev/null
printf '# Epic\n\n## Slices\n' > epic.md
before=$(md5sum < "$FAKEGH_STATE")
"$queue" edit-body --issue 1 --body-file epic.md --dry-run >/dev/null 2>&1; check "dry run exits 0" "$?" "0"
check "dry run writes nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"

echo "T41 the spec gate accepts a marker at the start of the body"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: in-body\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/body.md
printf '<!-- spec: in-body -->\n\n## Problem Statement\nx\n' > marked-body.md
"$queue" edit-body --issue 2 --body-file marked-body.md >/dev/null 2>&1; check "the body was published" "$?" "0"
approval_on 2 .ai/specs/body.md
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/body.md >/dev/null 2>&1
check "a body marker satisfies the gate" "$?" "0"
has "agent:plan" "$(labels_of_issue 2)" "the rung moved"

echo "T41b a spec with no marker in either place is still refused"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: nowhere\nstatus: ready\ngate: passed\nissue: 3\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/nowhere.md
out=$("$queue" move --issue 3 --to agent:plan --spec .ai/specs/nowhere.md 2>&1)
check "no marker exits 1" "$?" "1"
contains "marker" "$out" "the refusal names the marker"
contains "publish-spec" "$out" "the refusal names the fix"

echo "T41c the file half still refuses what it refused before"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: draft\nstatus: draft\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/draft.md
out=$("$queue" move --issue 2 --to agent:plan --spec .ai/specs/draft.md 2>&1)
check "a draft still fails" "$?" "1"
contains "not 'ready'" "$out" "the refusal names the status"
printf -- '---\ntopic: owned\nstatus: ready\ngate: passed\nissue: 5\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/owned.md
out=$("$queue" move --issue 2 --to agent:plan --spec .ai/specs/owned.md 2>&1)
check "a spec owned by another issue exits 1" "$?" "1"
contains "owned by issue 5" "$out" "the refusal names the owner"

echo "T42 publish-spec comments a ready spec and leaves the issue body alone"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/two.md
before=$(field 2 body)
out=$("$queue" publish-spec --spec .ai/specs/two.md --issue 2 2>&1); check "publish exits 0" "$?" "0"
contains "route: human:approve" "$out" "the route is printed for the caller"
contains "spec: .ai/specs/two.md" "$out" "the spec is named in the report"
check "the marker is on the issue" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- spec: two-transports -->"))] | length' "$FAKEGH_STATE")" "1"
check "the issue body was not touched" "$(field 2 body)" "$before"
check "the frontmatter stayed out" "$(last_comment 2 | grep -c '^topic:')" "0"
contains "## Problem Statement" "$(jq -r '.issues[] | select(.number==2) | .comments[-2].body // ""' "$FAKEGH_STATE")" "the spec body landed under the marker"
out=$("$queue" publish-spec --spec .ai/specs/two.md --issue 3 2>&1)
contains "already names issue 2" "$out" "a spec owned by another issue is refused"
check "the refused publish recorded nothing" "$(grep -c '^issue: 2$' .ai/specs/two.md)" "1"
check "the file now names the issue" "$(grep -c '^issue: 2$' .ai/specs/two.md)" "1"
check "and the shape it went in" "$(grep -c '^spec_in: comment$' .ai/specs/two.md)" "1"
"$queue" approve-spec --issue 2 --spec .ai/specs/two.md >/dev/null 2>&1
check "the spec then reaches agent:plan" "$?" "0"
has "agent:plan" "$(labels_of_issue 2)" "the rung moved"

echo "T42b a spec recording a failed gate is refused"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: too-big\nstatus: needs-triage\ngate: failed — scope: too big\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/bad.md
"$queue" publish-spec --spec .ai/specs/bad.md --issue 2 >/dev/null 2>&1; check "failed gate exits 1" "$?" "1"
check "nothing was posted" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "0"

echo "T42c an identical repeat is announced, a revised spec is posted"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: one\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/one.md
"$queue" publish-spec --spec .ai/specs/one.md --issue 2 >/dev/null 2>&1; check "first publish exits 0" "$?" "0"
out=$("$queue" publish-spec --spec .ai/specs/one.md --issue 2 2>&1); check "identical repeat exits 0" "$?" "0"
contains "already" "$out" "the repeat is announced"
check "one marker stays" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- spec:"))] | length' "$FAKEGH_STATE")" "1"
printf -- '---\ntopic: one\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nchanged\n\n## Success Criteria\nx\n' > .ai/specs/one.md
"$queue" publish-spec --spec .ai/specs/one.md --issue 2 >/dev/null 2>&1; check "a revision is posted" "$?" "0"
check "two markers are on the thread" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- spec:"))] | length' "$FAKEGH_STATE")" "2"
check "recover prints the newest" "$("$queue" recover-spec --issue 2 | grep -c changed)" "1"

echo "T42d publish-spec --new puts the marked spec in the issue body"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: fresh\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/fresh.md
"$queue" publish-spec --spec .ai/specs/fresh.md --new --kind kind:feature --priority priority:normal >/dev/null 2>&1
check "new spec issue exits 0" "$?" "0"
contains "<!-- spec: fresh -->" "$(field 20 body)" "the spec is the issue body, under its marker"
check "the title is the capitalized topic, with no prefix" "$(field 20 title)" "Fresh"
contains "## Problem Statement" "$(field 20 body)" "the spec text is there"
has "human:approve" "$(labels_of_issue 20)" "the new issue carries the rung"
has "kind:feature" "$(labels_of_issue 20)" "the new issue carries the kind"
check "the triage marker is the only comment" "$(jq -r '.issues[] | select(.number==20) | [.comments[] | select(.body | startswith("<!-- triage:"))] | length' "$FAKEGH_STATE")" "1"
check "the file now names the new issue" "$(grep -c '^issue: 20$' .ai/specs/fresh.md)" "1"
check "and records the body shape" "$(grep -c '^spec_in: body$' .ai/specs/fresh.md)" "1"
"$queue" approve-spec --issue 20 --spec .ai/specs/fresh.md >/dev/null 2>&1
check "a body-published spec passes the gate" "$?" "0"

echo "T42g publish-spec --new humanizes the title and keeps the raw marker"

newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/two.md
"$queue" publish-spec --spec .ai/specs/two.md --new --kind kind:feature --priority priority:normal >/dev/null 2>&1
check "slug topic publish exits 0" "$?" "0"
check "the title is humanized" "$(field 20 title)" "Two transports"
check "the marker keeps the raw topic" "$(field 20 body | head -1)" "<!-- spec: two-transports -->"

newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: use_GL-transports\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/caps.md
"$queue" publish-spec --spec .ai/specs/caps.md --new --kind kind:feature --priority priority:normal >/dev/null 2>&1
check "caps topic publish exits 0" "$?" "0"
check "underscores become spaces and capitals survive" "$(field 20 title)" "Use GL transports"
check "the marker keeps the caps topic" "$(field 20 body | head -1)" "<!-- spec: use_GL-transports -->"

newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: plain-topic\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/flag.md
"$queue" publish-spec --spec .ai/specs/flag.md --topic flag-topic_x --new --kind kind:feature --priority priority:normal >/dev/null 2>&1
check "flag topic publish exits 0" "$?" "0"
check "the flag topic is humanized" "$(field 20 title)" "Flag topic x"
check "the marker keeps the flag topic" "$(field 20 body | head -1)" "<!-- spec: flag-topic_x -->"

newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: ---___\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/sep.md
before=$(jq '[.issues[] | select(.number >= 20)] | length' "$FAKEGH_STATE")
out=$("$queue" publish-spec --spec .ai/specs/sep.md --new --kind kind:feature --priority priority:normal 2>&1); rc=$?
check "a separator-only topic exits 1" "$rc" "1"
contains "---___" "$out" "the refusal names the topic"
check "no issue was created for a separator topic" "$(jq '[.issues[] | select(.number >= 20)] | length' "$FAKEGH_STATE")" "$before"
check "the spec file still names no issue" "$(grep -c '^issue: 0$' .ai/specs/sep.md)" "1"
out=$("$queue" publish-spec --spec .ai/specs/sep.md --new --kind kind:feature --priority priority:normal --dry-run 2>&1); rc=$?
check "a dry run of a separator topic exits 1" "$rc" "1"
contains "---___" "$out" "the dry run refusal names the topic"

echo "T42e publish-spec --new refuses a bad file before creating anything"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: not-ready\nstatus: draft\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/draft.md
"$queue" publish-spec --spec .ai/specs/draft.md --new --kind kind:feature --priority priority:normal >/dev/null 2>&1
check "a draft is refused at creation" "$?" "1"
check "nothing was created" "$(jq '[.issues[] | select(.number >= 20)] | length' "$FAKEGH_STATE")" "0"
"$queue" publish-spec --spec .ai/specs/nope.md --issue 2 >/dev/null 2>&1; check "a missing spec exits 1" "$?" "1"
"$queue" publish-spec --spec .ai/specs/draft.md >/dev/null 2>&1; check "neither --issue nor --new exits 1" "$?" "1"

echo "T42f publish-spec refuses a spec with no Success Criteria heading"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: no-criteria\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n' > .ai/specs/no-criteria.md
out=$("$queue" publish-spec --spec .ai/specs/no-criteria.md --issue 2 2>&1); check "no Success Criteria exits 1" "$?" "1"
contains "Success Criteria" "$out" "the refusal names the heading"
out=$("$queue" move --issue 2 --to agent:plan --spec .ai/specs/no-criteria.md 2>&1); check "move with no Success Criteria exits 1" "$?" "1"
contains "Success Criteria" "$out" "the move refusal names the heading"

echo "T42f recover-spec prints the newest marked spec, else the body"
newrepo; seed; "$queue" init >/dev/null
out=$("$queue" recover-spec --issue 4 2>&1); check "recover exits 0" "$?" "0"
contains "no headings here" "$out" "with no marker it falls back to the body"

echo "T43 search answers the dedupe lookup"
newrepo; seed; "$queue" init >/dev/null
out=$("$queue" search --query "transports" 2>&1); check "search exits 0" "$?" "0"
contains "#2" "$out" "a title match is found"
contains "two transports" "$out" "the title is printed"
out=$("$queue" search --query "no media yet" 2>&1); contains "#2" "$out" "a body match is found"
out=$("$queue" search --query "no such words anywhere" 2>&1); check "no match prints nothing" "$out" ""

echo "T43b search honours --state and --json"
newrepo; seed; "$queue" init >/dev/null
out=$("$queue" search --query "closed but queued" 2>&1); check "closed is hidden by default" "$out" ""
out=$("$queue" search --query "closed but queued" --state closed 2>&1); contains "#6" "$out" "--state closed finds it"
out=$("$queue" search --query "closed but queued" --state all 2>&1); contains "#6" "$out" "--state all finds it"
rm -f "$tmp/gh.log"
out=$(FAKEGH_LOG="$tmp/gh.log" "$queue" search --query "transports" --json 2>&1)
check "json carries the number" "$(printf '%s' "$out" | jq -r '.[0].number')" "2"
check "json carries the title" "$(printf '%s' "$out" | jq -r '.[0].title')" "scope: two transports"
check "a bare --json still asks for the default pair" \
  "$(grep -c -- '--json number,title$' "$tmp/gh.log")" "1"

rm -f "$tmp/gh.log"
out=$(FAKEGH_LOG="$tmp/gh.log" "$queue" search --query "transports" --json number,title,labels 2>&1)
check "a field list is passed through to gh" \
  "$(grep -c -- '--json number,title,labels$' "$tmp/gh.log")" "1"
check "the field list reaches the json output" \
  "$(printf '%s' "$out" | jq -r '.[0] | .labels | map(.name) | join(",")')" "kind:feature,priority:normal"

out=$("$queue" search --query "transports" --json number,sausage 2>&1)
check "an unknown field exits 1" "$?" "1"
contains "unknown: sausage" "$out" "the refused field is named"
contains "number,title,labels,state,url" "$out" "the allowed fields are printed"

echo "T43c search refuses an empty query and exits 2 with no tracker"
newrepo; seed; "$queue" init >/dev/null
"$queue" search >/dev/null 2>&1; check "no query exits 1" "$?" "1"
"$queue" search --query "" >/dev/null 2>&1; check "an empty query exits 1" "$?" "1"
FAKEGH_NO_REPO=1 "$queue" search --query x >/dev/null 2>&1; check "no repo exits 2" "$?" "2"

echo "T43d search announces a truncated page"
newrepo; seed; "$queue" init >/dev/null
QUEUE_MAX_ISSUES=1 "$queue" search --query "scope" 2>search-warn.txt
contains "hit the page limit" "$(cat search-warn.txt)" "a truncated page is announced"
QUEUE_MAX_ISSUES=1 "$queue" search --query "scope" --json 2>search-json-warn.txt >/dev/null
contains "hit the page limit" "$(cat search-json-warn.txt)" "json mode announces a truncated page"

echo "T44 the usage and the reference name every new verb"
out=$("$queue" --help 2>&1)
for verb in create comment edit-body publish-spec recover-spec search; do
  contains "  $verb" "$out" "the help lists $verb"
done

echo "T44b the reference states the write rules"
out=$("$queue" docs 2>&1)
contains "## Tracker writes" "$out" "the reference has a write section"
contains "renders as a blank" "$out" "the marker rule is written down"
contains "at most one" "$out" "the one-route rule is written down"
contains "recover-spec" "$out" "the reference names the recovery verb"
contains "agent:plan" "$out" "the reference says either spec form reaches the rung"
case "$out" in
  *spec-driven-development*) bad "no retired skill is named" "the reference still names it" ;;
  *) ok "no retired skill is named" ;;
esac
contains "entry gate" "$out" "the reference names the entry gate as the inline writer"

echo "T45 human:question parks a question with no answer and no kind"
newrepo; seed; "$queue" init >/dev/null
"$queue" park --issue 4 --to human:question --reason "is X feasible" >/dev/null 2>&1
check "park to human:question exits 0" "$?" "0"
check "the question label landed" "$(labels_of_issue 4)" "human:question"
contains "Parked at human:question" "$(last_comment 4)" "the reason is recorded"
"$queue" park --issue 4 --to human:nope --reason x >/dev/null 2>&1
check "an unknown park target exits 1" "$?" "1"
"$queue" park --issue 4 --to human:question >/dev/null 2>&1
check "a park with no reason exits 1" "$?" "1"
out=$("$queue" verify 2>&1)
case "$out" in *"#4"*) bad "a parked question is not drift" "$out" ;; *) ok "a parked question is not drift" ;; esac
hasnt "V12" "$out" "no kind is demanded of a question"

printf -- '## Question\n\nis X feasible?\n' > question.md
echo "T45b create files a question without a kind"
out=$("$queue" create --title "question: is X feasible" --body-file question.md --park human:question 2>&1)
check "create --park human:question exits 0" "$?" "0"
contains "#20" "$out" "prints the new number"
check "the label landed" "$(labels_of_issue 20)" "human:question"

printf -- '## Question\n\nis Y feasible?\n' > q2.md
"$queue" create --title "question: is Y feasible" --body-file q2.md --park human:triage >/dev/null 2>&1
check "human:triage still demands a kind" "$?" "1"

echo "T45c a question cannot reach a rung without an answer"
newrepo; seed; "$queue" init >/dev/null
printf -- '## Question\n\nis X feasible?\n\n## Why it matters\nit decides the plan\n' > q.md
"$queue" create --title "question: is X feasible" --body-file q.md --park human:question >/dev/null 2>&1
"$queue" kind --issue 20 --to kind:feature >/dev/null 2>&1
"$queue" priority --issue 20 --to priority:normal >/dev/null 2>&1
out=$("$queue" move --issue 20 --to agent:spec 2>&1)
check "the unanswered question is refused" "$?" "1"
contains "holds no answer" "$out" "the refusal names the missing answer"
check "the label did not move" "$(labels_of_issue 20)" "human:question kind:feature priority:normal"

printf -- '## Outcome\nX is feasible via the queue lock\n\n## Boundary\n- Does: reuse the lock\n- Does not: retry policy\n' > answered.md
"$queue" edit-body --issue 20 --body-file answered.md >/dev/null 2>&1
"$queue" move --issue 20 --to agent:spec >/dev/null 2>&1
check "the answered question reaches agent:spec" "$?" "0"
check "the label moved" "$(labels_of_issue 20)" "kind:feature priority:normal agent:spec"

echo "T46 verify reports a ready spec that no issue names, and reconcile only points at it"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: loose\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/loose.md
out=$("$queue" verify 2>&1); check "verify exits 3" "$?" "3"
contains "V13" "$out" "a ready spec with no issue is drift"
contains ".ai/specs/loose.md" "$out" "the finding names the file"
out=$("$queue" verify --json 2>&1)
contains '"rule":"V13"' "$out" "the rule is machine-readable too"
contains "publish-spec" "$("$queue" reconcile 2>&1)" "reconcile points at the command, not at a label move"
check "reconcile did not publish the spec" "$(grep -c '^issue: 0$' .ai/specs/loose.md)" "1"
contains "V13" "$("$queue" verify 2>&1)" "the finding survives reconcile"

newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: loose\nstatus: draft\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/loose.md
case "$("$queue" verify 2>&1)" in *"V13"*) bad "a draft is not drift" ;; *) ok "a draft is not drift" ;; esac

newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: loose\nstatus: ready\ngate: passed\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/loose.md
contains "V13" "$("$queue" verify 2>&1)" "an absent issue line is not published either"

newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: standalone\nstatus: ready\ngate: passed\nissue: none\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/standalone.md
case "$("$queue" verify 2>&1)" in *"V13"*) bad "issue: none is deliberate, not drift" ;; *) ok "issue: none is deliberate, not drift" ;; esac

newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/published.md
case "$("$queue" verify 2>&1)" in *"V13"*) bad "a published spec is not drift" ;; *) ok "a published spec is not drift" ;; esac

printf -- '%%s\n\nnot frontmatter at all\n' '---' > .ai/specs/bare.md
case "$("$queue" verify 2>&1)" in *"V13"*) bad "a spec with no topic is not a candidate" ;; *) ok "a spec with no topic is not a candidate" ;; esac

echo "T46b publishing rewrites only the two frontmatter fields"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: tidy\nstatus: ready\ngate: passed\nissue: 0\nspec_in: comment\nrepo: o/r\n---\n\n## Problem Statement\nkeep me\n\n## Success Criteria\nx\n' > .ai/specs/tidy.md
cp .ai/specs/tidy.md "$tmp/before.md"
"$queue" publish-spec --spec .ai/specs/tidy.md --issue 2 --dry-run >/dev/null 2>&1
cmp -s .ai/specs/tidy.md "$tmp/before.md" && ok "a dry run writes nothing" || bad "a dry run writes nothing"
"$queue" publish-spec --spec .ai/specs/tidy.md --issue 2 >/dev/null 2>&1
check "the issue number landed" "$(grep -c '^issue: 2$' .ai/specs/tidy.md)" "1"
check "the shape landed" "$(grep -c '^spec_in: comment$' .ai/specs/tidy.md)" "1"
check "the field kept its position" "$(sed -n 5p .ai/specs/tidy.md)" "issue: 2"
check "the body survived" "$(grep -c 'keep me' .ai/specs/tidy.md)" "1"
check "the close-out landed" "$(grep -c '^Issue #2:' .ai/specs/tidy.md)" "1"

newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: noissue\nstatus: ready\ngate: passed\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/noissue.md
"$queue" publish-spec --spec .ai/specs/noissue.md --new --kind kind:feature --priority priority:normal >/dev/null 2>&1
check "a spec with no issue line publishes" "$?" "0"
check "the line was added" "$(grep -c '^issue: 20$' .ai/specs/noissue.md)" "1"

echo "T46c a CRLF spec keeps its line endings when the fields are rewritten"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\r\ntopic: crlf\r\nstatus: ready\r\ngate: passed\r\nissue: 0\r\n---\r\n\r\n## Problem Statement\r\nx\r\n\r\n## Success Criteria\r\nx\r\n' > .ai/specs/crlf.md
"$queue" publish-spec --spec .ai/specs/crlf.md --issue 2 >/dev/null 2>&1
check "the publish succeeded" "$?" "0"
check "the file is still CRLF" "$(grep -c $'\r' .ai/specs/crlf.md)" "$(wc -l < .ai/specs/crlf.md)"
check "the number landed" "$(grep -c '^issue: 2' .ai/specs/crlf.md)" "1"

echo "T46d a spec with no frontmatter block is refused, not corrupted"
newrepo; seed; "$queue" init >/dev/null
printf '# plain markdown\n\n## Problem Statement\nx\n' > .ai/specs/plain.md
out=$("$queue" publish-spec --spec .ai/specs/plain.md --issue 2 2>&1)
check "refused" "$?" "1"
contains "no 'topic'" "$out" "the refusal names the missing field"
check "the file was not touched" "$(head -1 .ai/specs/plain.md)" "# plain markdown"

echo "T46e --new refuses a spec that already names an issue, instead of binding it to two"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: owned\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/owned.md
cp .ai/specs/owned.md "$tmp/owned-before.md"
out=$("$queue" publish-spec --spec .ai/specs/owned.md --new --kind kind:feature --priority priority:normal 2>&1)
check "a spec that names an issue cannot be published as a new one" "$?" "1"
contains "already names issue 2" "$out" "the refusal names the issue it belongs to"
check "nothing was created" "$(jq '[.issues[] | select(.number >= 20)] | length' "$FAKEGH_STATE")" "0"
cmp -s .ai/specs/owned.md "$tmp/owned-before.md" && ok "the file was not rewritten" || bad "the file was not rewritten"
out=$("$queue" publish-spec --spec .ai/specs/owned.md --issue 2 2>&1)
check "publishing it onto its own issue still works" "$?" "0"
check "the number is unchanged" "$(grep -c '^issue: 2$' .ai/specs/owned.md)" "1"

echo "T59a a spec outside the specs directory is refused"
newrepo; seed; "$queue" init >/dev/null
mkdir -p docs
printf -- '---\ntopic: outside\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > docs/outside.md
out=$("$queue" move --issue 2 --to agent:plan --spec docs/outside.md 2>&1)
check "move refuses an outside spec" "$?" "1"
contains "docs/outside.md" "$out" "the message names the file"
contains ".ai/specs" "$out" "the message names the specs directory"
hasnt "agent:plan" "$(labels_of_issue 2)" "the rung did not move"

echo "T59b the escape hatch accepts an outside spec and prints why"
newrepo; seed; "$queue" init >/dev/null
mkdir -p docs
printf -- '---\ntopic: outside\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > docs/outside.md
marker_on 2 '<!-- spec: outside -->

## Problem Statement
x'
approval_on 2 docs/outside.md
out=$("$queue" move --issue 2 --to agent:plan --spec docs/outside.md --outside-reason "vendor doc" 2>&1)
check "move with a reason exits 0" "$?" "0"
contains "vendor doc" "$out" "the reason is printed"
contains "docs/outside.md" "$out" "the file is named"
has "agent:plan" "$(labels_of_issue 2)" "the rung moved"

echo "T59c the configured specs directory is the one that counts"
newrepo; seed; "$queue" init >/dev/null
printf 'specs = docs/ai/specs\n' > .ai-paths
mkdir -p docs/ai/specs
printf -- '---\ntopic: configured\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > docs/ai/specs/configured.md
printf -- '---\ntopic: stale\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/stale.md
marker_on 2 '<!-- spec: configured -->

## Problem Statement
x'
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/stale.md >/dev/null 2>&1
check "the default dir is refused once .ai-paths moved it" "$?" "1"
approval_on 2 docs/ai/specs/configured.md
"$queue" move --issue 2 --to agent:plan --spec docs/ai/specs/configured.md >/dev/null 2>&1
check "the configured dir is accepted" "$?" "0"

echo "T59d a linked worktree accepts the main checkout's specs directory"
newrepo; seed; "$queue" init >/dev/null
git init -q .
git -c user.email=t@t -c user.name=t commit -q --allow-empty -m base
git worktree add -q "$tmp/wt"
printf -- '---\ntopic: shared\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/shared.md
marker_on 2 '<!-- spec: shared -->

## Problem Statement
x'
cd "$tmp/wt" || exit 1
approval_on 2 "$tmp/work/.ai/specs/shared.md"
"$queue" move --issue 2 --to agent:plan --spec "$tmp/work/.ai/specs/shared.md" >/dev/null 2>&1
check "the main checkout's spec is accepted from the worktree" "$?" "0"
cd "$tmp/work" || exit 1

echo "T59e publish-spec refuses an outside spec in both shapes"
newrepo; seed; "$queue" init >/dev/null
mkdir -p docs
printf -- '---\ntopic: outside\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > docs/outside.md
out=$("$queue" publish-spec --spec docs/outside.md --issue 2 2>&1); check "publish refuses an outside spec" "$?" "1"
contains "docs/outside.md" "$out" "the message names the file"
contains ".ai/specs" "$out" "the message names the specs directory"
contains "--outside-reason" "$out" "the message names the escape hatch"
check "nothing was posted" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "0"
"$queue" publish-spec --spec docs/outside.md --new --kind kind:feature --priority priority:normal >/dev/null 2>&1
check "the new shape refuses it too" "$?" "1"
check "no issue was created" "$(jq '[.issues[] | select(.number >= 20)] | length' "$FAKEGH_STATE")" "0"

echo "T59f the escape hatch publishes an outside spec and prints why"
out=$("$queue" publish-spec --spec docs/outside.md --issue 2 --outside-reason "vendor doc" 2>&1)
check "publish with a reason exits 0" "$?" "0"
contains "vendor doc" "$out" "the reason is printed"
check "the marker landed" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- spec: outside -->"))] | length' "$FAKEGH_STATE")" "1"
check "the file records the issue" "$(grep -c '^issue: 2$' docs/outside.md)" "1"

echo "T60a recover-spec --write puts a lost spec back and move accepts it"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/two.md
"$queue" publish-spec --spec .ai/specs/two.md --issue 2 >/dev/null 2>&1
"$queue" approve-spec --issue 2 --spec .ai/specs/two.md >/dev/null 2>&1
rm .ai/specs/two.md
out=$("$queue" recover-spec --issue 2 --write 2>&1); check "write exits 0" "$?" "0"
written=$(ls .ai/specs/*.md)
contains "$written" "$out" "the command prints the path it wrote"
check "the file carries the topic" "$(grep -c '^topic: two-transports$' "$written")" "1"
check "the file is ready" "$(grep -c '^status: ready$' "$written")" "1"
check "the file records the passed gate" "$(grep -c '^gate: passed — recovered ' "$written")" "1"
check "the file names the issue" "$(grep -c '^issue: 2$' "$written")" "1"
check "the file records the comment shape" "$(grep -c '^spec_in: comment$' "$written")" "1"
check "no base is invented" "$(grep -c '^base:' "$written")" "0"
check "no repo is invented" "$(grep -c '^repo:' "$written")" "0"
check "the marker line is not in the file" "$(grep -c '<!-- spec:' "$written")" "0"
contains "## Problem Statement" "$(cat "$written")" "the body came back"
"$queue" move --issue 2 --to agent:plan --spec "$written" >/dev/null 2>&1
check "move accepts the recovered file" "$?" "0"
out=$("$queue" verify 2>&1)
case "$out" in *"V3 #2 "*) bad "verify stops reporting the issue" "V3 #2 is still there" ;; *) ok "verify stops reporting the issue" ;; esac

echo "T60b a body-published spec recovers once, with the body shape"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: fresh\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/fresh.md
"$queue" publish-spec --spec .ai/specs/fresh.md --new --kind kind:feature --priority priority:normal >/dev/null 2>&1
rm .ai/specs/fresh.md
"$queue" recover-spec --issue 20 --write >/dev/null 2>&1; check "write exits 0" "$?" "0"
written=$(ls .ai/specs/*.md)
check "the topic comes from the marker" "$(grep -c '^topic: fresh$' "$written")" "1"
check "the shape is body" "$(grep -c '^spec_in: body$' "$written")" "1"
out=$("$queue" recover-spec --issue 20 --write 2>&1); check "a second write exits 1" "$?" "1"
contains "$written" "$out" "the refusal names the file"
check "still one file" "$(ls .ai/specs/*.md | wc -l | tr -d ' ')" "1"

echo "T60c recover without --write still prints and writes nothing"
newrepo; seed; "$queue" init >/dev/null
out=$("$queue" recover-spec --issue 4 2>&1); check "print-only exits 0" "$?" "0"
contains "no headings here" "$out" "the body is printed"
check "no file was written" "$(ls .ai/specs | wc -l | tr -d ' ')" "0"

echo "T65 a recovered spec records evidence, not a verdict it cannot prove"
newrepo; seed; "$queue" init >/dev/null
git init -q -b main; git config user.email t@example.com; git config user.name t
printf 'x\n' > a.py; git add -A; git commit -qm base
printf -- '---
topic: two-transports
status: ready
gate: passed
issue: 2
revision: 1
---

## Problem Statement
x

## Success Criteria
x
' > .ai/specs/two.md
"$queue" publish-spec --spec .ai/specs/two.md --issue 2 >/dev/null 2>&1
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/two.md >/dev/null 2>&1
rm .ai/specs/two.md
out=$("$queue" recover-spec --issue 2 --write 2>&1); check "write exits 0" "$?" "0"
written=$(ls .ai/specs/*.md)
check "ready at agent:plan" "$(grep -c '^status: ready$' "$written")" "1"
check "the gate records its evidence" "$(grep -c '^gate: passed — recovered ' "$written")" "1"
check "the base is HEAD" "$(grep -c "^base: $(git rev-parse HEAD)$" "$written")" "1"
check "no touches are invented" "$(grep -c '^touches:' "$written")" "0"
check "the recovery is marked" "$(grep -c '^recovered: ' "$written")" "1"
check "the revision falls back to 1" "$(grep -c '^revision: 1$' "$written")" "1"
check "a revision table is added" "$(grep -c '^## Revisions$' "$written")" "1"
contains "the recovery commit" "$out" "the print says what the base means"

echo "T65b recovery at agent:spec writes a draft, not a passed gate"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1; check "the issue reaches agent:spec" "$?" "0"
marker_on 2 '<!-- spec: half -->

## Problem Statement
x'
out=$("$queue" recover-spec --issue 2 --write 2>&1); check "write exits 0" "$?" "0"
written=$(ls .ai/specs/*.md)
check "the status is draft" "$(grep -c '^status: draft$' "$written")" "1"
check "the gate names the work" "$(grep -c '^gate: needs-recovery$' "$written")" "1"
contains "status: draft" "$out" "the print names the unfinished state"
out=$("$queue" move --issue 2 --to agent:plan --spec "$written" 2>&1); check "a draft cannot move up" "$?" "1"

echo "T65c a recovered spec takes its revision from the plan that recorded it"
newrepo; seed; "$queue" init >/dev/null
printf -- '---
topic: drift
status: ready
gate: passed
issue: 2
revision: 3
---

## Problem Statement
x

## Success Criteria
x
' > .ai/specs/drift.md
mkdir -p .ai/plans/2026-01-01-x
printf -- '---
issue: 2
spec: .ai/specs/drift.md@3
---

# plan
' > .ai/plans/2026-01-01-x/00-index.md
rm .ai/specs/drift.md
marker_on 2 '<!-- spec: drift -->

## Problem Statement
x'
"$queue" recover-spec --issue 2 --write >/dev/null 2>&1; check "write exits 0" "$?" "0"
check "the revision comes from the plan" "$(grep -c '^revision: 3$' .ai/specs/*.md)" "1"

echo "T51 priority sets one value and replaces the old one"
newrepo; seed; "$queue" init >/dev/null
"$queue" priority --issue 2 --to priority:low >/dev/null 2>&1
check "the priority landed" "$(labels_of_issue 2)" "kind:feature priority:low"
"$queue" priority --issue 2 --to priority:urgent >/dev/null 2>&1
check "one value, not two" "$(labels_of_issue 2)" "kind:feature priority:urgent"
contains "priority: urgent" "$("$queue" priority --issue 2 --to priority:urgent 2>&1)" "the change is reported"

echo "T51b priority refuses a value outside the four"
out=$("$queue" priority --issue 2 --to priority:whatever 2>&1); rc=$?
check "an unknown value exits 1" "$rc" "1"
contains "priority:urgent" "$out" "the refusal names the valid values"

echo "T51c a missed label write exits 3"
newrepo; seed; "$queue" init >/dev/null
rc=$(FAKEGH_DROP_LABELS=priority:high "$queue" priority --issue 2 --to priority:high \
       >/dev/null 2>&1; echo $?)
check "a silent miss is not a success" "$rc" "3"

echo "T51d init creates the four labels and stays idempotent"
newrepo; seed
"$queue" init >/dev/null 2>&1
for p in urgent high normal low; do
  has "priority:$p" "$(jq -r '[.labels[].name]|join(" ")' "$FAKEGH_STATE")" "init created priority:$p"
done
check "a second init does not fail" "$("$queue" init >/dev/null 2>&1; echo $?)" "0"

echo "T47 list orders the frontier by priority, then issue number"
newrepo; seed; "$queue" init >/dev/null
unblock_3
for n in 2 3 5; do "$queue" move --issue $n --to agent:spec >/dev/null 2>&1; done
"$queue" priority --issue 2 --to priority:low >/dev/null 2>&1
"$queue" priority --issue 3 --to priority:urgent >/dev/null 2>&1
"$queue" priority --issue 5 --to priority:normal >/dev/null 2>&1
order=$("$queue" list --stage agent:spec 2>/dev/null | cut -f1 | paste -sd, -)
check "urgent, then normal, then low" "$order" "3,5,2"

echo "T47b equal priority falls back to issue number"
newrepo; seed; "$queue" init >/dev/null
unblock_3
for n in 2 3 5; do
  "$queue" move --issue $n --to agent:spec >/dev/null 2>&1
  "$queue" priority --issue $n --to priority:normal >/dev/null 2>&1
done
check "issue order when the ranks tie" \
  "$("$queue" list --stage agent:spec 2>/dev/null | cut -f1 | paste -sd, -)" "2,3,5"

echo "T47c an unprioritised issue sorts last but is still listed"
newrepo; seed; "$queue" init >/dev/null
for n in 2 5; do "$queue" move --issue $n --to agent:spec >/dev/null 2>&1; done
"$queue" priority --issue 5 --to priority:low >/dev/null 2>&1
check "the unprioritised one is last, not hidden" \
  "$("$queue" list --stage agent:spec 2>/dev/null | cut -f1 | paste -sd, -)" "2,5"

echo "T47d priority never promotes a blocked issue into view"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
unblock_3
"$queue" move --issue 3 --to agent:spec >/dev/null 2>&1
block_3
"$queue" priority --issue 3 --to priority:urgent >/dev/null 2>&1
case "$("$queue" list --stage agent:spec 2>/dev/null)" in
  *"3	"*) bad "urgent but blocked stays hidden" "" ;;
  *) ok "urgent but blocked stays hidden" ;;
esac

echo "T47e list --json carries the priority"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
"$queue" priority --issue 2 --to priority:high >/dev/null 2>&1
contains '"priority":"priority:high"' "$("$queue" list --stage agent:spec --json 2>&1)" \
  "the field is emitted for a caller that wants to sort"

echo "T48 verify reports a queued issue with no priority"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == 2:
        i["labels"] = [x for x in i["labels"] if not x.startswith("priority:")]
json.dump(d, open(p, "w"), indent=1)
PY
out=$("$queue" verify 2>&1)
contains "V14 #2" "$out" "the queued issue is named"
"$queue" priority --issue 2 --to priority:normal >/dev/null 2>&1
out=$("$queue" verify 2>&1)
case "$out" in *"V14 #2"*) bad "the finding clears once set" "$out" ;; *) ok "the finding clears once set" ;; esac

echo "T48b a human-lane issue needs no priority"
newrepo; seed; "$queue" init >/dev/null
"$queue" park --issue 4 --to human:triage --reason "needs routing" >/dev/null 2>&1
case "$("$queue" verify 2>&1)" in
  *"V14 #4"*) bad "human:triage is exempt" "" ;;
  *) ok "human:triage is exempt" ;;
esac

echo "T48c the epic is exempt"
newrepo; seed; "$queue" init >/dev/null
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == 1: i["labels"] = ["kind:epic"]
json.dump(d, open(p, "w"), indent=1)
PY
case "$("$queue" verify 2>&1)" in
  *"V14 #1"*) bad "an epic is a container" "" ;;
  *) ok "an epic is a container" ;;
esac
case "$("$queue" verify 2>&1)" in
  *"V1 #1"*) bad "an epic needs no queue label" "" ;;
  *) ok "an epic needs no queue label" ;;
esac

echo "T48d two priorities is a finding"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
"$queue" priority --issue 2 --to priority:high >/dev/null 2>&1
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == 2:
        i["labels"].append("priority:low")
json.dump(d, open(p, "w"))
PY
out=$("$queue" verify 2>&1)
contains "2 priority labels" "$out" "the stacked pair is named"

echo "T48e reconcile does not invent a priority"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
"$queue" reconcile >/dev/null 2>&1
check "no priority was guessed" "$(labels_of_issue 2)" "kind:feature priority:normal agent:spec"

echo "T49 create lands the kind and the priority in one call"
newrepo; seed; "$queue" init >/dev/null
printf '## Outcome\nx\n\n## Boundary\ny\n' > /tmp/slice.md
n=$("$queue" create --title "scope: one" --body-file /tmp/slice.md \
      --kind kind:feature --priority priority:high 2>/dev/null | tr -dc '0-9')
has "priority:high" "$(labels_of_issue "$n")" "the priority rode the create"
has "kind:feature" "$(labels_of_issue "$n")" "the kind still landed"

echo "T49b create refuses an unknown priority before creating anything"
newrepo; seed; "$queue" init >/dev/null
before=$(jq '.issues | length' "$FAKEGH_STATE")
out=$("$queue" create --title "scope: bad" --body-file /tmp/slice.md \
        --kind kind:feature --priority priority:nope 2>&1); rc=$?
check "an unknown value exits 1" "$rc" "1"
contains "priority:urgent" "$out" "the refusal names the valid values"
check "no issue was created" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"

echo "T49c a priority is never required"
newrepo; seed; "$queue" init >/dev/null
rc=$("$queue" create --title "bug: plain" --body-file /tmp/slice.md --kind kind:bug >/dev/null 2>&1; echo $?)
check "a create without a priority still succeeds" "$rc" "0"

echo "T49d a question takes neither a kind nor a priority"
newrepo; seed; "$queue" init >/dev/null
printf '## Question\nis X feasible?\n' > /tmp/q.md
rc=$("$queue" create --title "is X feasible" --body-file /tmp/q.md \
       --park human:question >/dev/null 2>&1; echo $?)
check "the question route is unchanged" "$rc" "0"

echo "T50 the reference names the priority axis, its rule and the sort"
ref=$("$queue" docs)
for p in priority:urgent priority:high priority:normal priority:low; do
  contains "$p" "$ref" "the reference lists $p"
done
contains "At most one \`priority:\`" "$ref" "the single-value rule is stated"
contains "V14" "$ref" "the drift rule is named"
contains "by priority" "$ref" "the order is stated"

echo "T51e kind and priority stay independent, one value each"
newrepo; seed; "$queue" init >/dev/null
for v in kind:bug kind:feature kind:task; do "$queue" kind --issue 2 --to $v >/dev/null 2>&1; done
for p in priority:urgent priority:high priority:normal priority:low; do
  "$queue" priority --issue 2 --to $p >/dev/null 2>&1
done
check "exactly one kind survives the cycle" \
  "$(jq -r '[.issues[] | select(.number==2) | .labels[] | select(startswith("kind:"))] | length' "$FAKEGH_STATE")" "1"
check "exactly one priority survives the cycle" \
  "$(jq -r '[.issues[] | select(.number==2) | .labels[] | select(startswith("priority:"))] | length' "$FAKEGH_STATE")" "1"
check "the last kind and the last priority are the ones present" \
  "$(labels_of_issue 2)" "kind:task priority:low"

echo "T52 wait returns once CI flips to green"
newrepo; seed; "$queue" init >/dev/null
rm -f /tmp/gh.log
FAKEGH_LOG=/tmp/gh.log FAKEGH_CHECKS=pending-then-green "$queue" wait --pr 2 --timeout 30 --interval 15 >/tmp/wait-out.txt 2>&1
check "green exits 0" "$?" "0"
contains "checks green on #2 (1 check" "$(cat /tmp/wait-out.txt)" "one result line names the PR and the count"
check "the wait polled twice" "$(grep -c "pr checks" /tmp/gh.log)" "2"

echo "T53 wait names the failing check and stops at once"
newrepo; seed; "$queue" init >/dev/null
rm -f /tmp/gh.log
FAKEGH_LOG=/tmp/gh.log FAKEGH_CHECKS=red "$queue" wait --pr 2 --timeout 600 --interval 15 >/tmp/wait-red.txt 2>&1
check "red exits 1" "$?" "1"
contains "check failed on #2: lint" "$(cat /tmp/wait-red.txt)" "the failing check is named"
check "red polls exactly once" "$(grep -c "pr checks" /tmp/gh.log)" "1"

echo "T54 a wait that never turns green reports the recheck"
newrepo; seed; "$queue" init >/dev/null
FAKEGH_CHECKS=pending "$queue" wait --pr 2 --timeout 16 --interval 15 >/tmp/wait-pending.txt 2>&1
check "timeout exits 1" "$?" "1"
contains "checks still pending on #2 after 16s; recheck with: work-queue wait --pr 2" "$(cat /tmp/wait-pending.txt)" "the message names the PR and the recheck"

echo "T55 empty checks, bad flags, and dry run"
newrepo; seed; "$queue" init >/dev/null
FAKEGH_CHECKS=empty "$queue" wait --pr 2 --timeout 600 --interval 15 >/tmp/wait-empty.txt 2>&1
check "empty exits 0" "$?" "0"
contains "no checks on #2; nothing to wait for" "$(cat /tmp/wait-empty.txt)" "the note says there was nothing to wait for"
"$queue" wait --timeout 600 --interval 15 >/dev/null 2>&1; check "a missing PR exits 1" "$?" "1"
"$queue" wait --pr 2 --timeout 9999 --interval 15 >/dev/null 2>&1; check "a timeout past the max exits 1" "$?" "1"
"$queue" wait --pr 2 --timeout 600 --interval 5 >/dev/null 2>&1; check "an interval below the floor exits 1" "$?" "1"
"$queue" wait --pr 2 --timeout abc --interval 15 >/dev/null 2>&1; check "a non-integer timeout exits 1" "$?" "1"
FAKEGH_NO_REPO=1 "$queue" wait --pr 2 --timeout 600 --interval 15 >/dev/null 2>&1; check "no tracker exits 2" "$?" "2"
before=$(md5sum < "$FAKEGH_STATE")
"$queue" wait --pr 2 --timeout 600 --interval 15 --dry-run >/dev/null 2>&1
check "dry run exits 0" "$?" "0"
check "dry run writes nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"

echo "read helpers return PR state, default branch, and branch landing proofs"
newrepo; seed; "$queue" init >/dev/null
seed_pr 7 OPEN feat/open
seed_pr 9 MERGED feat/pr
out=$(python3 -c "import sys; sys.path.insert(0, '$here/..'); from work_queue import github; t = github.GitHubTracker(); v = t.pr_view(9); print(v['state'], v['head']); print(t.default_branch())")
check "pr_view reads the merged PR record" "$out" "merged feat/pr
main"
out=$(python3 -c "import sys; sys.path.insert(0, '$here/..'); from work_queue import github; print(github.GitHubTracker().pr_view(99))")
check "a missing PR reads as None, not as empty data" "$out" "None"

echo "a planned done close needs landing evidence before anything changes"
planned() { mkdir -p .ai/plans/2026-01-01-x; printf -- '---\nissue: %s\n---\n\n# plan\n' "$1" > .ai/plans/2026-01-01-x/00-index.md; }
newrepo; seed; "$queue" init >/dev/null; planned 2
seed_pr 7 OPEN feat/open; seed_pr 8 CLOSED feat/closed; seed_pr 9 MERGED feat/pr
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
before=$(md5sum < "$FAKEGH_STATE")
out=$("$queue" close --issue 2 --reason done 2>&1); check "no evidence exits 1" "$?" "1"
contains "needs landing evidence" "$out" "the refusal names the missing evidence"
check "nothing changed without evidence" "$(md5sum < "$FAKEGH_STATE")" "$before"
out=$("$queue" close --issue 2 --reason done --pr 7 2>&1); check "an open PR exits 1" "$?" "1"; contains "is open" "$out" "the refusal names the PR state"
out=$("$queue" close --issue 2 --reason done --pr 8 2>&1); check "a closed unmerged PR exits 1" "$?" "1"
out=$("$queue" close --issue 2 --reason done --pr 9 --branch feat/wrong 2>&1); check "a branch that is not the PR head exits 1" "$?" "1"; contains "not 'feat/wrong'" "$out" "the refusal names the mismatch"
out=$("$queue" close --issue 2 --reason done --pr 99 2>&1); check "an unreadable PR exits 2" "$?" "2"; contains "could not read pull request #99" "$out" "the refusal names the failed read"
check "the planned issue stayed open through every refusal" "$(field 2 state)" "OPEN"
before=$(md5sum < "$FAKEGH_STATE")
"$queue" close --issue 2 --reason done --pr 9 --dry-run >/dev/null 2>&1; check "a merged PR dry run exits 0" "$?" "0"
check "the dry run wrote nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"
"$queue" close --issue 2 --reason done --pr 9 >/dev/null 2>&1; check "a merged PR closes the planned issue" "$?" "0"
check "the state reason is completed" "$(field 2 state_reason)" "completed"
check "the queue label is stripped" "$(labels_of_issue 2)" "kind:feature priority:normal"

echo "evidence flags on an ungated close are refused; triage closes stay ungated"
newrepo; seed; "$queue" init >/dev/null; planned 4; seed_pr 9 MERGED feat/pr
out=$("$queue" close --issue 4 --reason wontfix --pr 9 2>&1); check "evidence on wontfix exits 1" "$?" "1"
contains "only apply" "$out" "the refusal says when the flags apply"
"$queue" close --issue 4 --reason wontfix --note "by design" >/dev/null 2>&1; check "wontfix on a planned issue exits 0" "$?" "0"
newrepo; seed; "$queue" init >/dev/null; planned 5
"$queue" close --issue 5 --reason dup --of 2 >/dev/null 2>&1; check "dup on a planned issue exits 0" "$?" "0"

echo "branch evidence closes after a local merge and after a squash, and refuses before either"
gitrepo() {
  newrepo; seed; "$queue" init >/dev/null; planned 2
  printf '.ai/\n' > .gitignore; git init -q -b main; git config user.email t@example.com; git config user.name t
  echo a > a.txt; git add -A; git commit -qm base
  git checkout -qb feat/x; echo b > b.txt; git add -A; git commit -qm feature
  git checkout -q main
}
gitrepo
out=$("$queue" close --issue 2 --reason done --branch feat/x 2>&1); check "an unmerged branch exits 1" "$?" "1"
contains "is not on 'main'" "$out" "the refusal names the base"
check "the issue stayed open" "$(field 2 state)" "OPEN"
git merge -q --no-ff feat/x -m merge >/dev/null 2>&1
"$queue" close --issue 2 --reason done --branch feat/x >/dev/null 2>&1; check "a merged branch closes the issue" "$?" "0"
gitrepo
git merge -q --squash feat/x >/dev/null 2>&1; git commit -qm squash >/dev/null 2>&1
"$queue" close --issue 2 --reason done --branch feat/x >/dev/null 2>&1; check "a squashed branch closes the issue" "$?" "0"
gitrepo
git merge -q --squash feat/x >/dev/null 2>&1; git commit -qm squash >/dev/null 2>&1
git checkout -q feat/x; echo c > c.txt; git add -A; git commit -qm later; git checkout -q main
out=$("$queue" close --issue 2 --reason done --branch feat/x 2>&1); check "a branch that grew after the squash exits 1" "$?" "1"
check "the issue stayed open after the refused squash close" "$(field 2 state)" "OPEN"

echo "T40 the tracker boundary holds"
# dev-tools/work-queue/work_queue/github.py owns every gh shape; callers use helpers.
check "no --jq outside github.py" \
  "$(grep -rn -- '--jq' "$here/../work_queue/"*.py | grep -v 'work_queue/github.py' | wc -l | tr -d ' ')" "0"
check "no repos/ path outside github.py" \
  "$(grep -rn 'repos/' "$here/../work_queue/"*.py | grep -v 'work_queue/github.py' | wc -l | tr -d ' ')" "0"

echo "T41 the tracker contract holds for every backend"
newrepo
out=$(PYTHONPATH="$here/.." python3 "$here/test_contract.py" memory 2>&1)
check "the memory backend satisfies the contract" "$?" "0"
contains "0 failed (memory)" "$out" "no failure on the memory backend"

newrepo; seed; seed_pr 9 MERGED feat/pr
out=$(PYTHONPATH="$here/.." python3 "$here/test_contract.py" github 2>&1)
check "the github backend satisfies the contract" "$?" "0"
contains "0 failed (github)" "$out" "no failure on the github backend"

# dev-tools/work-queue/tests/test.sh
echo "T89 the github contract refuses a direct run without the fake setup"
newrepo
mkdir -p "$tmp/stub"
cat > "$tmp/stub/gh" <<SH
#!/usr/bin/env bash
touch "$tmp/gh-was-called"
exit 1
SH
chmod +x "$tmp/stub/gh"
rm -f "$tmp/gh-was-called"
out=$(env -u FAKEGH_STATE PATH="$tmp/stub:$PATH" PYTHONPATH="$here/.." python3 "$here/test_contract.py" github 2>&1); rc=$?
check "github contract without FAKEGH_STATE exits 2" "$rc" "2"
contains "FAKEGH_STATE" "$out" "refusal names FAKEGH_STATE"
contains "tests/test.sh" "$out" "refusal names the safe command"
check "no tracker call without FAKEGH_STATE" "$([ -e "$tmp/gh-was-called" ] && echo yes || echo no)" "no"
printf '{"issues": [], "labels": []}\n' > "$tmp/stub-state.json"
out=$(FAKEGH_STATE="$tmp/stub-state.json" PATH="$tmp/stub:$PATH" PYTHONPATH="$here/.." python3 "$here/test_contract.py" github 2>&1); rc=$?
check "github contract with a non-fake gh exits 2" "$rc" "2"
contains "fake wrapper" "$out" "refusal names the fake wrapper"
check "no tracker call with a non-fake gh" "$([ -e "$tmp/gh-was-called" ] && echo yes || echo no)" "no"
out=$(env -u FAKEGH_STATE PATH="$tmp/stub:$PATH" PYTHONPATH="$here/.." python3 "$here/test_contract.py" memory 2>&1); rc=$?
check "memory contract runs without the fake setup" "$rc" "0"
contains "0 failed (memory)" "$out" "memory contract passes"

echo "T42 no provider grammar outside github.py"
check "no gh argument literal outside github.py" \
  "$(grep -rn '\["issue"\|\["label"\|\["pr"\|\["api"\|"repos/"\|"--jq"\|"OPEN"\|"MERGED"' "$here/../work_queue/"*.py | grep -v 'work_queue/github.py' | wc -l | tr -d ' ')" "0"
check "no subprocess outside github.py and artefacts.py" \
  "$(grep -rln 'subprocess' "$here/../work_queue/"*.py | grep -v 'github.py\|artefacts.py' | wc -l | tr -d ' ')" "0"
check "no module named gh is left" \
  "$(ls "$here/../work_queue/gh.py" 2>/dev/null | wc -l | tr -d ' ')" "0"

plan_label() { python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == 2: i["labels"] = ["agent:plan"]
json.dump(d, open(p, "w"), indent=1)
PY
}

echo "T43 a subdirectory run finds what the root wrote"
newrepo; seed; "$queue" init >/dev/null
git init -q .
printf 'specs = .ai/specs\n' > .ai-paths
printf -- '---\ntopic: subdir-fix\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n' \
  > .ai/specs/2026-12-11-subdir.md
plan_label
mkdir -p "$tmp/fakebin"
printf '#!/usr/bin/env bash\nexit 1\n' > "$tmp/fakebin/ai-path"
cp "$tmp/fakebin/ai-path" "$tmp/fakebin/uvx"
chmod +x "$tmp/fakebin/ai-path" "$tmp/fakebin/uvx"
mkdir -p sub/deeper; cd sub/deeper
out=$(PATH="$tmp/fakebin:$PATH" "$queue" verify 2>&1)
case "$out" in *"V3 #2"*) bad "a subdirectory run finds the root spec" ;; *) ok "a subdirectory run finds the root spec" ;; esac

echo "T44 a stub ai-path proves the delegation"
newrepo; git init -q .
mkdir -p "$tmp/stubbin" "$tmp/stubspecs" "$tmp/stubplans"
cat > "$tmp/stubbin/ai-path" <<EOF
#!/usr/bin/env bash
echo "QUEUE_SPECS_DIR=$tmp/stubspecs"
echo "QUEUE_PLANS_DIR=$tmp/stubplans"
echo "AI_PATH_PROJECT=stubproj"
echo "AI_PATH_ROOT=\$PWD"
EOF
chmod +x "$tmp/stubbin/ai-path"
printf -- '---\ntopic: delegated\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n' \
  > "$tmp/stubspecs/delegated.md"
plan_label
out=$(PATH="$tmp/stubbin:$PATH" "$queue" verify 2>&1)
case "$out" in *"V3 #2"*) bad "the queue reads what the stub ai-path names" ;; *) ok "the queue reads what the stub ai-path names" ;; esac

echo "T45 a run outside every checkout names its project"
newrepo; seed; "$queue" init >/dev/null
git init -q .
proj=$(pwd -P)
printf -- '---\ntopic: named-project\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n' \
  > .ai/specs/named.md
plan_label
mkdir -p "$tmp/aihome"
cat > "$tmp/aihome/projects.toml" <<EOF
[projects.demo]
root = "$proj"
EOF
cd "$tmp" || exit 1
out=$(PATH="$here/../../ai-path/bin:$PATH" AI_PATH_HOME="$tmp/aihome" AI_PATH_PROJECT=demo \
  "$queue" verify 2>&1)
case "$out" in *"V3 #2"*) bad "AI_PATH_PROJECT resolves from outside" ;; *) ok "AI_PATH_PROJECT resolves from outside" ;; esac

echo "T56 verify reports a spec whose base moved under its touches"
newrepo; seed; "$queue" init >/dev/null
git init -q -b main; git config user.email t@example.com; git config user.name t
printf 'x\n' > a.py; printf 'x\n' > b.py; printf 'x\n' > c.py; printf 'x\n' > d.py
git add -A; git commit -qm base
base=$(git rev-parse HEAD)
spec56() {
  if [ "$1" = none ]; then
    printf -- '---\ntopic: drift\nstatus: ready\ngate: passed\nissue: 2\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/drift.md
  else
    printf -- '---\ntopic: drift\nstatus: ready\ngate: passed\nissue: 2\nrevision: 1\nbase: %s\ntouches:\n  - d.py\n  - c.py\n  - b.py\n  - a.py\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' "$1" > .ai/specs/drift.md
  fi
}
spec56 "$base"
case "$("$queue" verify 2>&1)" in *"V15 #2"*) bad "no V15 while base is HEAD" "" ;; *) ok "no V15 while base is HEAD" ;; esac
printf 'y\n' > a.py; printf 'y\n' > b.py; printf 'y\n' > c.py; printf 'y\n' > d.py
git add -A; git commit -qm move
out=$("$queue" verify 2>&1)
contains "V15 #2 spec .ai/specs/drift.md base moved in 1 commit(s): a.py, b.py, c.py" "$out" "V15 names the count and the first three paths"
case "$out" in *"d.py"*) bad "the fourth path stays out of the detail" "$out" ;; *) ok "the fourth path stays out of the detail" ;; esac
spec56 "$(git rev-parse HEAD)"
case "$("$queue" verify 2>&1)" in *"V15 #2"*) bad "V15 clears when base is HEAD again" "" ;; *) ok "V15 clears when base is HEAD again" ;; esac
side=$(git commit-tree HEAD^{tree} -m side)
spec56 "$side"
contains "base $side is not an ancestor of main" "$("$queue" verify 2>&1)" "a diverged base gets the diverged line"
spec56 none
case "$("$queue" verify 2>&1)" in *"V15 #2"*) bad "a spec with no base gives no line" "" ;; *) ok "a spec with no base gives no line" ;; esac
git checkout -q -b feature56
spec56 "$(git rev-parse HEAD)"
case "$("$queue" verify 2>&1)" in *"V15 #2"*) bad "no V15 on feature while main matches base" "" ;; *) ok "no V15 on feature while main matches base" ;; esac
git checkout -q main
printf 'z\n' > d.py; git add d.py; git commit -qm main-move
git checkout -q feature56
out=$("$queue" verify 2>&1)
contains "V15 #2 spec .ai/specs/drift.md base moved in 1 commit(s): d.py" "$out" "V15 reads the default branch not HEAD"

echo "T57 verify reports a plan written from an older spec revision"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: drift\nstatus: ready\ngate: passed\nissue: 2\nrevision: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/drift.md
mkdir -p .ai/plans/2026-01-01-x
plan57() {
  printf -- '---\nissue: 2\nspec: .ai/specs/drift.md@%s\nbase: abc\n---\n\n# plan\n' "$1" > .ai/plans/2026-01-01-x/00-index.md
}
plan57 1
contains "V16 #2 plan .ai/plans/2026-01-01-x was written from spec revision 1, spec is at revision 2" "$("$queue" verify 2>&1)" "V16 names the plan and both revisions"
plan57 2
case "$("$queue" verify 2>&1)" in *"V16 #2"*) bad "equal revisions give no line" "" ;; *) ok "equal revisions give no line" ;; esac
printf -- '---\nissue: 2\nbase: abc\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/00-index.md
case "$("$queue" verify 2>&1)" in *"V16 #2"*) bad "a plan with no spec field gives no line" "" ;; *) ok "a plan with no spec field gives no line" ;; esac


echo "T58 a gh timeout is a failed call"
out=$(PYTHONPATH="$here/.." python3 "$here/test_timeout.py" 2>&1)
check "the timeout cases pass" "$?" "0"
contains "0 failed (timeout)" "$out" "no failure on timeout"

echo "T59 link records a blocking edge and reads it back"
newrepo; seed; "$queue" init >/dev/null
out=$("$queue" link --issue 5 --blocked-by 2 2>&1)
check "link exit" "$?" "0"
contains "#5 blocked by #2" "$out" "link names both issues"
check "the edge landed" "$(field 5 blocked_by)" "2"
"$queue" link --issue 5 --blocked-by 2 >/dev/null 2>&1
check "a repeat exits 0" "$?" "0"
check "a repeat keeps one edge" "$(field 5 blocked_by)" "2"
for bad in "--issue 5 --blocked-by 5" "--issue 5" "--issue 5 --blocked-by two" "--issue 5 --blocked-by 2 --nope 1"; do
  "$queue" link $bad >/dev/null 2>&1
  check "link refuses $bad" "$?" "1"
done
cp "$FAKEGH_STATE" "$tmp/before.json"
out=$("$queue" link --issue 5 --blocked-by 3 --dry-run 2>&1)
check "dry link exit" "$?" "0"
contains "would link" "$out" "a dry run says what it would do"
cmp -s "$tmp/before.json" "$FAKEGH_STATE" && ok "a dry run wrote nothing" || bad "a dry run wrote nothing"
FAKEGH_DROP_DEPS=1 "$queue" link --issue 5 --blocked-by 3 >/dev/null 2>&1
check "a dropped edge exits 3" "$?" "3"

echo "T70 link records a parent edge and reads it back"
newrepo; seed; "$queue" init >/dev/null
out=$("$queue" link --issue 5 --parent 1 2>&1)
check "parent link exit" "$?" "0"
contains "#5 child of #1" "$out" "parent link names both issues"
check "the child landed" "$(field 1 children)" "5"
"$queue" link --issue 5 --parent 1 >/dev/null 2>&1
check "a repeat parent link exits 0" "$?" "0"
check "a repeat keeps one child" "$(field 1 children)" "5"
for bad in "--issue 5 --parent 5" "--issue 5" "--issue 5 --parent two" "--issue 5 --parent 1 --blocked-by 2"; do
  "$queue" link $bad >/dev/null 2>&1
  check "parent link refuses $bad" "$?" "1"
done
"$queue" link --issue 5 --parent 3 >/dev/null 2>&1
check "a second parent exits 3" "$?" "3"
check "the child stayed with its parent" "$(field 1 children)" "5"
check "no child landed on the second parent" "$(jq -r '.issues[] | select(.number==3) | .children // [] | length' "$FAKEGH_STATE")" "0"
cp "$FAKEGH_STATE" "$tmp/before.json"
out=$("$queue" link --issue 4 --parent 1 --dry-run 2>&1)
check "dry parent link exit" "$?" "0"
contains "would link #4 as a child of #1" "$out" "a dry parent run says what it would do"
cmp -s "$tmp/before.json" "$FAKEGH_STATE" && ok "a dry parent run wrote nothing" || bad "a dry parent run wrote nothing"
FAKEGH_DROP_SUBISSUES=1 "$queue" link --issue 4 --parent 1 >/dev/null 2>&1
check "a dropped parent write exits 3" "$?" "3"

echo "T80 close refuses while a linked child is open"
newrepo; seed; "$queue" init >/dev/null
"$queue" link --issue 2 --parent 1 >/dev/null 2>&1
"$queue" link --issue 3 --parent 1 >/dev/null 2>&1
before=$(md5sum < "$FAKEGH_STATE")
out=$("$queue" close --issue 1 --reason done 2>&1); check "an open child refuses the close" "$?" "1"
contains "#1 has open children" "$out" "the refusal names the parent"
contains "#2" "$out" "the refusal names one open child"
contains "#3" "$out" "the refusal names the other open child"
check "the parent stayed open" "$(field 1 state)" "OPEN"
check "no comment landed on the parent" "$(last_comment 1)" ""
check "the refusal changed nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"
out=$("$queue" close --issue 1 --reason deferred --note later 2>&1); check "a deferred parent with open children is refused" "$?" "1"
check "no deferred label landed" "$(labels_of_issue 1)" ""
out=$("$queue" close --issue 1 --reason wontfix --concept probe --note x 2>&1); check "a wontfix parent with open children is refused" "$?" "1"
check "a refused wontfix writes no out-of-scope file" "$(ls .ai/out-of-scope 2>/dev/null | wc -l | tr -d ' ')" "0"
out=$(FAKEGH_FAIL_READS=sub-issues "$queue" close --issue 1 --reason done 2>&1); check "a failed child-list read exits 2" "$?" "2"
contains "could not read the children of #1" "$out" "the failed child-list read names the parent"
out=$(FAKEGH_FAIL_READS=labels "$queue" close --issue 1 --reason done 2>&1); check "a failed child read exits 2" "$?" "2"
contains "could not read #2" "$out" "the failed child read names the child"
check "a failed read changed nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"
out=$(cd "$here/.." && PATH="$PATH" python3 -c 'from work_queue.github import GitHubTracker; print(GitHubTracker().get_issue(6)["state"])')
check "an issue read carries its state" "$out" "closed"
"$queue" close --issue 5 --reason done >/dev/null 2>&1
check "a childless issue closes as before" "$?" "0"
check "the childless issue closed" "$(field 5 state)" "CLOSED"
"$queue" close --issue 1 --reason done --dry-run >/dev/null 2>&1
check "a dry run with an open child is refused too" "$?" "1"
"$queue" close --issue 2 --reason done >/dev/null 2>&1
check "the child #2 closed" "$(field 2 state)" "CLOSED"
"$queue" close --issue 3 --reason done >/dev/null 2>&1
check "the child #3 closed" "$(field 3 state)" "CLOSED"
out=$("$queue" close --issue 1 --reason done 2>&1); check "a parent with a closed linked child closes normally" "$?" "0"
check "the parent closed" "$(field 1 state)" "CLOSED"

echo "T81 close cascades to a parent once its children are all closed"
newrepo; seed; "$queue" init >/dev/null
for c in 2 3 5; do "$queue" link --issue $c --parent 1 >/dev/null 2>&1; done
"$queue" close --issue 2 --reason done >/dev/null 2>&1
check "the parent stays open while a sibling is open" "$(field 1 state)" "OPEN"
"$queue" close --issue 3 --reason wontfix --note "not needed" >/dev/null 2>&1
check "the parent still stays open" "$(field 1 state)" "OPEN"
out=$("$queue" close --issue 5 --reason deferred --note later 2>&1)
check "the last child close exits 0" "$?" "0"
check "the parent closed as done" "$(field 1 state) $(field 1 state_reason) $(last_comment 1 | grep -c 'all child issues are closed')" "CLOSED completed 1"
contains "#1 closed (done, all children closed)" "$out" "the cascade line names the parent"
check "no deferred label on the parent" "$(labels_of_issue 1)" ""
check "no out-of-scope file for the parent" "$(ls .ai/out-of-scope | tr '\n' ' ')" "blocked-slice.md "

echo "T82 a planned parent stops the cascade and stays open"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .ai/plans/2026-01-01-x; printf -- '---\nissue: 1\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/00-index.md
"$queue" link --issue 2 --parent 1 >/dev/null 2>&1
out=$("$queue" close --issue 2 --reason done 2>&1)
check "the child close exits 0" "$?" "0"
check "the child closed and the planned parent stayed open" "$(field 2 state) $(field 1 state)" "CLOSED OPEN"
contains "#1 left open: it has a plan and needs landing evidence" "$out" "the run names the planned parent"

echo "T83 a failed cascade read exits 2 and a dry run writes nothing"
newrepo; seed; "$queue" init >/dev/null
"$queue" link --issue 2 --parent 1 >/dev/null 2>&1
before=$(md5sum < "$FAKEGH_STATE")
FAKEGH_FAIL_READS=parent "$queue" close --issue 2 --reason done >/dev/null 2>&1
check "a failed parent read exits 2" "$?" "2"
FAKEGH_FAIL_READS=labels "$queue" close --issue 2 --reason done >/dev/null 2>&1
check "a failed parent state read exits 2" "$?" "2"
out=$("$queue" close --issue 2 --reason done --dry-run 2>&1)
check "a cascade dry run exits 0" "$?" "0"
contains "#1 closed (done, all children closed)" "$out" "the dry run names the parent"
check "the reads and the dry run changed nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"

echo "T84 close refuses a non-numeric issue number without a traceback"
newrepo; seed; "$queue" init >/dev/null
out=$("$queue" close --issue '#5' --reason done 2>&1); check "a non-numeric issue exits 1" "$?" "1"
contains "--issue N must be a number" "$out" "the refusal names the numeric requirement"
check "no traceback for a bad issue number" "$(printf '%s' "$out" | grep -c Traceback)" "0"

echo "T85 close cascade walks up through every completed parent"
newrepo; seed; "$queue" init >/dev/null
"$queue" link --issue 3 --parent 2 >/dev/null 2>&1
"$queue" link --issue 2 --parent 1 >/dev/null 2>&1
out=$("$queue" close --issue 3 --reason done 2>&1)
check "a three-level close exits 0" "$?" "0"
check "the chain closed to the root" "$(field 3 state) $(field 2 state) $(field 1 state)" "CLOSED CLOSED CLOSED"
contains "#1 closed (done, all children closed)" "$out" "the run names the root"
newrepo; seed; "$queue" init >/dev/null
"$queue" close --issue 2 --reason done >/dev/null 2>&1
"$queue" link --issue 4 --parent 3 >/dev/null 2>&1
"$queue" link --issue 3 --parent 2 >/dev/null 2>&1
"$queue" close --issue 4 --reason done >/dev/null 2>&1
check "the walk stops at a closed parent" "$(field 4 state) $(field 3 state) $(field 2 state)" "CLOSED CLOSED CLOSED"
check "the closed parent gained no second comment" "$(last_comment 2)" "Closing: done"

echo "T86 the upward walk stops on a repeated parent"
newrepo
out=$(PYTHONPATH="$here/.." python3 - <<'PY'
from work_queue import commands

class Cycle:
    def get_issue(self, n):
        return {"number": n, "state": "open"}
    def linked_children(self, n):
        return {1: [], 2: [1], 3: [2]}[n]
    def linked_parent(self, n):
        return {1: 2, 2: 3, 3: 2}[n]

commands.tracker.get = lambda: Cycle()
print(commands._containment_plan(1))
PY
)
check "the repeated parent ends the walk" "$out" "([2, 3], 0)"

echo "T87 the reference and the README name the containment rules"
out=$("$queue" docs 2>&1)
check "docs exit" "$?" "0"
contains "A close is refused with exit 1" "$out" "the reference states the open-child refusal"
contains "while any linked child is still open" "$out" "the refusal names the child state"
contains 'closes in the same run with reason `done`' "$out" "the reference states the cascade reason"
contains "A planned parent stays" "$out" "the reference states the planned-parent stop"
readme=$(cat "$here/../README.md")
contains "refuses while a linked child is open" "$readme" "the README names the open-child refusal"
contains "stops at a planned parent" "$readme" "the README names the planned-parent stop"

echo "T88 a pre-write label or assignee read failure writes nothing"
newrepo; seed; "$queue" init >/dev/null
before=$(md5sum < "$FAKEGH_STATE")
out=$(FAKEGH_FAIL_READS=labels "$queue" close --issue 5 --reason done 2>&1); check "a failed pre-write read exits 2" "$?" "2"
contains "could not read the labels of #5" "$out" "the pre-read failure names the target"
check "the target stayed open" "$(field 5 state)" "OPEN"
check "no comment landed" "$(last_comment 5)" ""
check "the failed pre-read changed nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"
newrepo; seed; "$queue" init >/dev/null
before=$(md5sum < "$FAKEGH_STATE")
out=$(FAKEGH_FAIL_READS=labels "$queue" close --issue 5 --reason wontfix --concept probe --note x 2>&1); check "a failed wontfix pre-read exits 2" "$?" "2"
check "no out-of-scope file was written" "$(ls .ai/out-of-scope 2>/dev/null | wc -l | tr -d ' ')" "0"
check "the wontfix target stayed open" "$(field 5 state)" "OPEN"
check "the wontfix pre-read changed nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"

echo "T60 the reference and the help name the link command"
out=$("$queue" docs 2>&1)
check "docs exit" "$?" "0"
contains "work-queue link --issue N (--blocked-by M | --parent M)" "$out" "the reference names link"
contains "work-queue link --issue N --parent M" "$out" "the reference names the parent edge"
contains "link --issue N (--blocked-by M | --parent M)" "$("$queue" --help 2>&1)" "the help lists link"

echo "T61 move refuses an agent rung with no priority"
newrepo; seed; "$queue" init >/dev/null
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == 2:
        i["labels"] = [x for x in i["labels"] if not x.startswith("priority:")]
json.dump(d, open(p, "w"), indent=1)
PY
out=$("$queue" move --issue 2 --to agent:spec 2>&1); check "exit 1" "$?" "1"
contains "has no priority label" "$out" "the refusal names the missing priority"
contains "work-queue priority --issue 2" "$out" "the refusal names the fix"
check "labels unchanged" "$(labels_of_issue 2)" "kind:feature"
"$queue" move --issue 2 --to agent:plan >/dev/null 2>&1; check "plan rung exit 1" "$?" "1"
"$queue" priority --issue 2 --to priority:low >/dev/null 2>&1
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1; check "exit 0 once set" "$?" "0"
has "priority:low" "$(labels_of_issue 2)" "the priority survives the move"
has "agent:spec" "$(labels_of_issue 2)" "the rung landed"
"$queue" park --issue 2 --to human:triage --reason "needs a person" >/dev/null 2>&1
check "park exit 0" "$?" "0"

echo "T59 create requires a priority on an agent landing"
newrepo; seed; "$queue" init >/dev/null
printf '## Outcome\nx\n\n## Boundary\ny\n' > /tmp/priority-lane.md
before=$(jq '.issues | length' "$FAKEGH_STATE")
out=$("$queue" create --title "slice: no priority" --body-file /tmp/priority-lane.md --kind kind:feature --label agent:spec 2>&1); check "exit 1" "$?" "1"
contains "is required when the issue lands on an agent lane" "$out" "the refusal names the rule"
check "no issue was created" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"
out=$("$queue" create --title "slice: generic only" --body-file /tmp/priority-lane.md --kind kind:feature --label agent:spec --label priority:high 2>&1); check "generic label exit 1" "$?" "1"
check "generic label created nothing" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"
out=$("$queue" create --title "slice: two values" --body-file /tmp/priority-lane.md --kind kind:feature --label agent:spec --priority priority:high --label priority:low 2>&1); check "two values exit 1" "$?" "1"
contains "takes one value" "$out" "the refusal names the single value rule"
check "two values created nothing" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"
n=$("$queue" create --title "slice: judged" --body-file /tmp/priority-lane.md --kind kind:feature --label agent:spec --priority priority:high 2>/dev/null | tr -dc '0-9')
check "a number came back" "$n" "20"
has "agent:spec" "$(labels_of_issue 20)" "the agent label landed"
has "priority:high" "$(labels_of_issue 20)" "the priority rode the create"
n=$("$queue" create --title "bug: parked" --body-file /tmp/priority-lane.md --kind kind:bug --park human:triage 2>/dev/null | tail -1 | tr -dc '0-9')
check "the parked number came back" "$n" "21"
has "human:triage" "$(labels_of_issue 21)" "the park landed"
check "no priority on the parked issue" "$(jq -r '.issues[] | select(.number==21) | [.labels[] | select(startswith("priority:"))] | length' "$FAKEGH_STATE")" "0"
out=$("$queue" create --title "bug: invalid generic" --body-file /tmp/priority-lane.md --kind kind:bug --park human:triage --label priority:nope 2>&1); check "invalid generic exit 1" "$?" "1"
contains "is not a valid priority" "$out" "the refusal names the valid values"
n=$("$queue" create --title "bug: judged" --body-file /tmp/priority-lane.md --kind kind:bug --park human:triage --priority priority:low 2>/dev/null | tail -1 | tr -dc '0-9')
check "the judged number came back" "$n" "22"
has "priority:low" "$(labels_of_issue 22)" "a judged priority rides along"
echo "T60d publish-spec requires complete route inputs"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: route\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/route.md
before=$(jq '[.issues[] | select(.number >= 20)] | length' "$FAKEGH_STATE")
out=$("$queue" publish-spec --spec .ai/specs/route.md --new --kind kind:feature 2>&1); check "missing priority exits 1" "$?" "1"
contains "priority" "$out" "the refusal names priority"
out=$("$queue" publish-spec --spec .ai/specs/route.md --new --priority priority:normal 2>&1); check "missing kind exits 1" "$?" "1"
contains "kind" "$out" "the refusal names kind"
out=$("$queue" publish-spec --spec .ai/specs/route.md --new --kind kind:feature --priority priority:normal --label agent:plan 2>&1); check "queue label in --label exits 1" "$?" "1"
contains "--label" "$out" "the refusal names --label"
check "no issue created" "$(jq '[.issues[] | select(.number >= 20)] | length' "$FAKEGH_STATE")" "$before"

echo "T60e publish-spec --new routes and reports"
out=$("$queue" publish-spec --spec .ai/specs/route.md --new --kind kind:feature --priority priority:normal --dry-run 2>&1); check "dry run exits 0" "$?" "0"
check "dry run created nothing" "$(jq '[.issues[] | select(.number >= 20)] | length' "$FAKEGH_STATE")" "$before"
check "dry run left issue field" "$(grep -c '^issue: 0$' .ai/specs/route.md)" "1"
out=$("$queue" publish-spec --spec .ai/specs/route.md --new --kind kind:feature --priority priority:normal 2>&1); check "publish exits 0" "$?" "0"
check "one issue created" "$(jq '[.issues[] | select(.number >= 20)] | length' "$FAKEGH_STATE")" "1"
has "human:approve" "$(labels_of_issue 20)" "the rung label landed"
has "kind:feature" "$(labels_of_issue 20)" "the kind label landed"
has "priority:normal" "$(labels_of_issue 20)" "the priority label landed"
check "the spec is the body" "$(field 20 body | head -1)" "<!-- spec: route -->"
check "the triage marker posted once" "$(jq -r '.issues[] | select(.number==20) | [.comments[] | select(.body | startswith("<!-- triage:"))] | length' "$FAKEGH_STATE")" "1"
contains "kind:feature, priority:normal" "$(last_comment 20)" "marker names kind and priority"
check "frontmatter issue" "$(grep -c '^issue: 20$' .ai/specs/route.md)" "1"
check "frontmatter shape" "$(grep -c '^spec_in: body$' .ai/specs/route.md)" "1"
check "close-out line" "$(grep -c '^Issue #20: once the plan is sealed' .ai/specs/route.md)" "1"
contains "issue:" "$out" "report names the issue"
contains "spec: .ai/specs/route.md" "$out" "report names the spec"
contains "route: human:approve" "$out" "report names the route"
contains "triage: posted" "$out" "report names the marker"
contains "close-out: Issue #20:" "$out" "report names close-out"
contains "next: work-queue approve-spec" "$out" "report names next"
contains "work-queue:" "$out" "report names the tool version"
contains "stop: publish complete; wait for a user request before planning or coding" "$out" "report says stop"
"$queue" approve-spec --issue 20 --spec .ai/specs/route.md >/dev/null 2>&1
case "$("$queue" verify 2>&1)" in *"#20"*) bad "verify reports no new drift" ;; *) ok "verify reports no new drift" ;; esac

echo "T60f publish-spec --issue uses existing labels"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/two.md
out=$("$queue" publish-spec --spec .ai/specs/two.md --issue 2 2>&1); check "existing issue exits 0" "$?" "0"
has "human:approve" "$(labels_of_issue 2)" "the rung label landed"
check "a spec comment landed" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- spec: two-transports -->"))] | length' "$FAKEGH_STATE")" "1"
check "the triage marker landed once" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- triage:"))] | length' "$FAKEGH_STATE")" "1"
check "frontmatter issue" "$(grep -c '^issue: 2$' .ai/specs/two.md)" "1"
check "frontmatter shape" "$(grep -c '^spec_in: comment$' .ai/specs/two.md)" "1"
check "publishing onto an existing issue keeps its title" "$(field 2 title)" "scope: two transports"

echo "T62 search --match regex reads the query as a pattern"
newrepo; seed; "$queue" init >/dev/null
out=$("$queue" search --query "transports?" 2>&1); check "keyword mode reads the pattern as text" "$out" ""
out=$("$queue" search --query "transports?" --match regex 2>&1); contains "#2" "$out" "regex mode matches the title"
out=$("$queue" search --query "no media|nothing here" --match regex 2>&1); contains "#2" "$out" "regex mode matches the body"
out=$("$queue" search --query "priority:normal" --match regex 2>&1); contains "#5" "$out" "regex mode matches a label name"
out=$("$queue" search --query "TRANSPORTS" --match regex 2>&1); contains "#2" "$out" "the match ignores case"
out=$("$queue" search --query "zzz|qqq" --match regex 2>&1); check "no match prints nothing" "$out" ""

echo "T62b regex mode honours --state and --json"
newrepo; seed; "$queue" init >/dev/null
out=$("$queue" search --query "closed but" --match regex 2>&1); check "a closed issue is hidden by default" "$out" ""
out=$("$queue" search --query "closed but" --match regex --state all 2>&1); contains "#6" "$out" "--state all finds it"
out=$("$queue" search --query "transports?" --match regex --json number,labels 2>&1)
check "the json keys are the requested ones" \
  "$(printf '%s' "$out" | jq -r '.[0] | keys | join(",")')" "labels,number"

echo "T62c a bad pattern and a bad --match value are refused"
newrepo; seed; "$queue" init >/dev/null
out=$("$queue" search --query "[" --match regex 2>&1); check "a bad pattern exits 1" "$?" "1"
contains "bad regex" "$out" "the refusal names the regex"
out=$("$queue" search --query "x" --match fuzzy 2>&1); check "an unknown --match value exits 1" "$?" "1"
contains "takes keyword or regex" "$out" "the accepted values are printed"

echo "T62d regex mode announces a truncated page"
newrepo; seed; "$queue" init >/dev/null
QUEUE_MAX_ISSUES=1 "$queue" search --query "scope" --match regex 2>regex-warn.txt >/dev/null
contains "hit the page limit" "$(cat regex-warn.txt)" "a truncated page is announced in regex mode"

echo "T63 a spec with no gate line cannot publish, and verify names it"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: no-verdict\nstatus: ready\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/no-verdict.md
out=$("$queue" publish-spec --spec .ai/specs/no-verdict.md --issue 2 2>&1); check "an absent gate exits 1" "$?" "1"
contains "gate" "$out" "the publish refusal names the gate"
check "nothing was posted" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "0"
marker_on 2 '<!-- spec: no-verdict -->'
out=$("$queue" move --issue 2 --to agent:plan --spec .ai/specs/no-verdict.md 2>&1); check "an absent gate cannot move" "$?" "1"
contains "gate" "$out" "the move refusal names the gate"
check "the rung stayed" "$(labels_of_issue 2)" "kind:feature priority:normal"
out=$("$queue" verify 2>&1); contains "V11 #2" "$out" "verify names the spec with no verdict"
out=$("$queue" reconcile 2>&1); contains "no gate verdict" "$out" "reconcile says why it skipped the spec"
hasnt "agent:plan" "$(labels_of_issue 2)" "reconcile did not promote the spec"

echo "T64 a passed gate with a trailing note still publishes and moves"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: noted\nstatus: ready\ngate: passed — two transports settled\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/noted.md
"$queue" publish-spec --spec .ai/specs/noted.md --issue 2 >/dev/null 2>&1; check "a noted pass publishes" "$?" "0"
"$queue" approve-spec --issue 2 --spec .ai/specs/noted.md >/dev/null 2>&1; check "a noted pass moves" "$?" "0"
has "agent:plan" "$(labels_of_issue 2)" "the rung moved"

echo "T65d a ticket body with no spec marker is not recovered"
newrepo; seed; "$queue" init >/dev/null
out=$("$queue" recover-spec --issue 2 --write 2>&1); check "write exits 1" "$?" "1"
contains "write the spec" "$out" "the refusal names the remedy"
check "no file was written" "$(ls .ai/specs | wc -l | tr -d ' ')" "0"

echo "T65e a dry run writes nothing"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
marker_on 2 '<!-- spec: half -->

## Problem Statement
x'
out=$("$queue" recover-spec --issue 2 --write --dry-run 2>&1); check "dry run exits 0" "$?" "0"
contains "would write" "$out" "the dry run says what it would do"
check "the dry run wrote nothing" "$(ls .ai/specs | wc -l | tr -d ' ')" "0"

echo "T66 reconcile restores a lost spec and keeps the rung"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/two.md
"$queue" publish-spec --spec .ai/specs/two.md --issue 2 >/dev/null 2>&1
"$queue" approve-spec --issue 2 --spec .ai/specs/two.md >/dev/null 2>&1
rm .ai/specs/two.md
out=$("$queue" reconcile 2>&1); check "reconcile exits 0" "$?" "0"
has "agent:plan" "$(labels_of_issue 2)" "the rung stayed"
contains "spec file recovered" "$out" "the comment names the recovery"
check "a file exists again" "$(ls .ai/specs/*.md | wc -l | tr -d ' ')" "1"
recovered=$(ls .ai/specs/*.md)
awk 'NR>1 && /^---$/{print "approved: chew-test"} {print}' "$recovered" > "$tmp/recovered.tmp" && cp "$tmp/recovered.tmp" "$recovered"
check "verify is clean" "$("$queue" verify >/dev/null 2>&1; echo $?)" "0"

echo "T66b nothing recoverable still parks for a human"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: gone\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/gone.md
marker_on 2 '<!-- spec: gone -->

## Problem Statement
x'
approval_on 2 .ai/specs/gone.md
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/gone.md >/dev/null 2>&1
rm .ai/specs/gone.md
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
for i in d["issues"]:
    if i["number"] == 2:
        i["comments"] = [c for c in i["comments"] if not c["body"].startswith("<!-- spec:")]
        i["body"] = "## Outcome\nx\n\n## Boundary\ny\n"
json.dump(d, open(sys.argv[1], "w"), indent=1)
PY
out=$("$queue" reconcile 2>&1); check "reconcile exits 0" "$?" "0"
has "human:triage" "$(labels_of_issue 2)" "the item parks for a human"
contains "no spec text" "$out" "the comment says why"

echo "T66c reconcile sends a lost plan back to agent:plan, not to a human"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: built\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/built.md
marker_on 2 '<!-- spec: built -->

## Problem Statement
x'
approval_on 2 .ai/specs/built.md
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/built.md >/dev/null 2>&1
mkdir -p .ai/plans/2026-01-01-x
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/00-index.md
(cd .ai/plans/2026-01-01-x && sha256sum 00-index.md > SEAL.sha256)
"$queue" move --issue 2 --to agent:build --plan .ai/plans/2026-01-01-x/00-index.md >/dev/null 2>&1
rm -rf .ai/plans/2026-01-01-x
out=$("$queue" reconcile 2>&1); check "reconcile exits 0" "$?" "0"
has "agent:plan" "$(labels_of_issue 2)" "the rung dropped one step, not to a human"
hasnt "agent:build" "$(labels_of_issue 2)" "the build label is gone"
contains "Re-plan from" "$out" "the comment names the next step"

echo "T66d an untyped item parks instead of taking an agent rung"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: untyped\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/untyped.md
marker_on 2 '<!-- spec: untyped -->

## Problem Statement
x'
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/untyped.md >/dev/null 2>&1
rm .ai/specs/untyped.md
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
for i in d["issues"]:
    if i["number"] == 2:
        i["labels"] = ["agent:plan"]
json.dump(d, open(sys.argv[1], "w"), indent=1)
PY
out=$("$queue" reconcile 2>&1); check "reconcile exits 0" "$?" "0"
has "human:triage" "$(labels_of_issue 2)" "the missing kind parks the item"
contains "kind and a priority" "$out" "the comment names what is missing"

fake_claim() { # $1 issue, $2 login, $3 started stamp
  python3 - "$FAKEGH_STATE" "$1" "$2" "$3" <<'PY'
import json, sys
p, n, who, started = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
d = json.load(open(p))
for i in d["issues"]:
    if i["number"] != n:
        continue
    if who not in i["assignees"]:
        i["assignees"].append(who)
    i["comments"].append({"id": 900 + n, "body": f"claim: {who}\n\n- work: plan\n- started: {started}\n- host: h", "author": who})
json.dump(d, open(p, "w"), indent=1)
PY
}

echo "T67 release clears a dead claim and keeps the rung"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: held\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/held.md
marker_on 2 '<!-- spec: held -->

## Problem Statement
x'
approval_on 2 .ai/specs/held.md
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/held.md >/dev/null 2>&1
fake_claim 2 other-agent 2020-01-01T00:00:00Z
contains "nothing claimable" "$(claim_clean "$queue" claim --stage agent:plan 2>&1)" "an assigned issue is off the frontier"
out=$("$queue" release --issue 2 --reason "session died" 2>&1); check "release exits 0" "$?" "0"
contains "#2 released from agent:plan" "$out" "the command prints the rung it kept"
check "the assignee is gone" "$(field 2 assignees)" ""
has "agent:plan" "$(labels_of_issue 2)" "the rung is unchanged"
check "the thread records why" "$(last_comment 2)" "Released from agent:plan: session died"
contains "release --issue" "$("$queue" --help 2>&1)" "the help names the release command"
"$queue" release --issue 2 --reason "again" >/dev/null 2>&1; check "a second release exits 1" "$?" "1"
"$queue" release --issue 2 >/dev/null 2>&1; check "no reason exits 1" "$?" "1"

echo "T67b release --stale clears the old claim and leaves the fresh one"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
"$queue" move --issue 5 --to agent:spec >/dev/null 2>&1
fake_claim 2 other-agent 2020-01-01T00:00:00Z
fake_claim 5 other-agent "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
out=$("$queue" release --stale --reason "night run died" 2>&1); check "exit 0" "$?" "0"
contains "#2 released from agent:spec" "$out" "the stale claim is named"
case "$out" in *"#5"*) bad "the fresh claim is left alone" "$out" ;; *) ok "the fresh claim is left alone" ;; esac
check "issue 2 is free" "$(field 2 assignees)" ""
check "issue 5 still holds" "$(field 5 assignees)" "other-agent"
WORK_QUEUE_CLAIM_TTL_HOURS=0 "$queue" release --stale --reason "ttl zero" >/dev/null 2>&1
check "a zero limit frees the fresh claim too" "$(field 5 assignees)" ""
"$queue" release --stale --issue 2 --reason x >/dev/null 2>&1; check "issue and stale together are refused" "$?" "1"

echo "T68 verify reports a claim older than the time to live"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
fake_claim 2 other-agent 2020-01-01T00:00:00Z
out=$("$queue" verify 2>&1); check "verify exits 3" "$?" "3"
contains "V17 #2" "$out" "the stale claim is drift"
contains "other-agent" "$out" "the finding names the login"
fake_claim 2 other-agent "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
case "$("$queue" verify 2>&1)" in *"V17 #2"*) bad "a fresh claim gives no line" ;; *) ok "a fresh claim gives no line" ;; esac
out=$(WORK_QUEUE_CLAIM_TTL_HOURS=0 "$queue" verify 2>&1)
case "$out" in *"V17 #2"*) ok "a zero limit reports the fresh claim" ;; *) bad "a zero limit reports the fresh claim" "$out" ;; esac

echo "T68b reconcile leaves a stale claim standing, and release clears the finding"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
fake_claim 2 other-agent 2020-01-01T00:00:00Z
"$queue" reconcile >/dev/null 2>&1; check "reconcile exits 0" "$?" "0"
contains "V17 #2" "$("$queue" verify 2>&1)" "reconcile leaves the claim alone"
has "agent:spec" "$(labels_of_issue 2)" "the rung did not move"
"$queue" release --issue 2 --reason "clearing it" >/dev/null 2>&1
case "$("$queue" verify 2>&1)" in *"V17 #2"*) bad "a released claim gives no V17" ;; *) ok "a released claim gives no V17" ;; esac

echo "T69 reconcile --dry-run writes no recovered spec"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: dry\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/dry.md
marker_on 2 '<!-- spec: dry -->

## Problem Statement
x'
approval_on 2 .ai/specs/dry.md
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/dry.md >/dev/null 2>&1
rm .ai/specs/dry.md
out=$("$queue" reconcile --dry-run 2>&1); check "the dry run exits 0" "$?" "0"
check "the dry run wrote nothing" "$(ls .ai/specs | wc -l | tr -d ' ')" "0"
has "agent:plan" "$(labels_of_issue 2)" "the dry run moved no label"
"$queue" reconcile >/dev/null 2>&1; check "the real run exits 0" "$?" "0"
check "the real run wrote the file" "$(ls .ai/specs/*.md | wc -l | tr -d ' ')" "1"

echo "T71 move to agent:plan appends the close-out line once"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: route\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n\n## Further Notes\n\nnote\n\n## Revisions\n' > .ai/specs/route.md
marker_on 2 '<!-- spec: route -->

## Problem Statement
x'
approval_on 2 .ai/specs/route.md
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/route.md >/dev/null 2>&1
check "move exits 0" "$?" "0"
check "the close-out line landed once" "$(grep -c '^Issue #2: once the plan is sealed' .ai/specs/route.md)" "1"
python3 - <<'PY'
from pathlib import Path
text = Path(".ai/specs/route.md").read_text()
assert text.index("## Further Notes") < text.index("Issue #2:") < text.index("## Revisions")
PY
check "the line sits inside Further Notes" "$?" "0"
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/route.md >/dev/null 2>&1
check "a repeat move exits 0" "$?" "0"
check "the close-out line is not duplicated" "$(grep -c '^Issue #2: once the plan is sealed' .ai/specs/route.md)" "1"

echo "T71b a dry move leaves the spec file unchanged"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: dry\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/dry.md
marker_on 2 '<!-- spec: dry -->

## Problem Statement
x'
approval_on 2 .ai/specs/dry.md
cp .ai/specs/dry.md "$tmp/dry-before.md"
"$queue" move --issue 2 --to agent:plan --spec .ai/specs/dry.md --dry-run >/dev/null 2>&1
check "dry move exits 0" "$?" "0"
cmp -s .ai/specs/dry.md "$tmp/dry-before.md" && ok "dry move left the spec file" || bad "dry move left the spec file"

# dev-tools/work-queue/tests/test.sh
echo "T72 issue reads carry their url"
newrepo; seed; "$queue" init >/dev/null
out=$(cd "$here/.." && PATH="$PATH" python3 -c 'from work_queue.github import GitHubTracker; print(GitHubTracker().get_issue(2)["url"])')
check "issue view returns a url" "$out" "https://github.com/o/r/issues/2"

# dev-tools/work-queue/tests/test.sh
echo "T76 publish-spec fills missing labels and refuses conflicts"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: notes\nstatus: ready\ngate: passed\nissue: 4\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/notes.md
out=$("$queue" publish-spec --spec .ai/specs/notes.md --issue 4 2>&1); check "missing labels exit 1" "$?" "1"
contains "kind" "$out" "the refusal names the kind fix"
check "nothing was posted" "$(jq -r '.issues[] | select(.number==4) | .comments | length' "$FAKEGH_STATE")" "0"
out=$("$queue" publish-spec --spec .ai/specs/notes.md --issue 4 --kind kind:feature --priority priority:normal 2>&1); check "labels filled and routed" "$?" "0"
has "kind:feature" "$(labels_of_issue 4)" "the kind label landed"
has "priority:normal" "$(labels_of_issue 4)" "the priority label landed"
has "human:approve" "$(labels_of_issue 4)" "the rung label landed"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/two.md
out=$("$queue" publish-spec --spec .ai/specs/two.md --issue 2 --priority priority:low 2>&1); check "conflicting priority exits 1" "$?" "1"
contains "already has priority" "$out" "the refusal names the existing priority"
out=$("$queue" publish-spec --spec .ai/specs/two.md --issue 2 --kind kind:bug 2>&1); check "conflicting kind exits 1" "$?" "1"
contains "already has kind" "$out" "the refusal names the existing kind"
check "a conflict posted nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "0"

echo "T77 publish-spec retries a partial write without duplicates"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: partial\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/partial.md
out=$(FAKEGH_DROP_COMMENTS=1 "$queue" publish-spec --spec .ai/specs/partial.md --new --kind kind:feature --priority priority:normal 2>&1); check "dropped marker exits 3" "$?" "3"
contains "triage marker" "$out" "the error names the missing marker"
contains "publish-spec --spec .ai/specs/partial.md --issue 20" "$out" "the error names the retry command"
check "the partial file names the issue" "$(grep -c '^issue: 20$' .ai/specs/partial.md)" "1"
out=$("$queue" publish-spec --spec .ai/specs/partial.md --issue 20 2>&1); check "retry exits 0" "$?" "0"
check "one triage marker after retry" "$(jq -r '.issues[] | select(.number==20) | [.comments[] | select(.body | startswith("<!-- triage:"))] | length' "$FAKEGH_STATE")" "1"
check "no duplicate spec comment" "$(jq -r '.issues[] | select(.number==20) | [.comments[] | select(.body | startswith("<!-- spec:"))] | length' "$FAKEGH_STATE")" "0"
check "one close-out line after retry" "$(grep -c '^Issue #20: once the plan is sealed' .ai/specs/partial.md)" "1"
out=$("$queue" publish-spec --spec .ai/specs/partial.md --issue 20 2>&1); check "a complete repeat exits 0" "$?" "0"
contains "triage: already present" "$out" "the repeat sees the existing marker"
check "the repeat keeps one triage marker" "$(jq -r '.issues[] | select(.number==20) | [.comments[] | select(.body | startswith("<!-- triage:"))] | length' "$FAKEGH_STATE")" "1"
check "the repeat keeps one close-out line" "$(grep -c '^Issue #20: once the plan is sealed' .ai/specs/partial.md)" "1"
check "the repeat posts zero spec comments" "$(jq -r '.issues[] | select(.number==20) | [.comments[] | select(.body | startswith("<!-- spec:"))] | length' "$FAKEGH_STATE")" "0"


# dev-tools/work-queue/tests/test.sh
echo "T78 the publish docs match the one-command route"
out=$("$queue" --help 2>&1)
contains "publish-spec --spec F (--new --kind K --priority P | --issue N" "$out" "the help names the new command shapes"
case "$out" in *"publish-spec --spec F (--issue N | --new)"*) bad "the help drops the old shape" ;; *) ok "the help drops the old shape" ;; esac
readme=$(cat "$here/../README.md")
contains "publish-spec --spec F (--new --kind K --priority P | --issue N" "$readme" "the README names the new command shapes"
contains "publish-spec publishes a ready spec and routes it in one command" "$readme" "the README explains the command"
out=$("$queue" docs 2>&1)
contains "publish-spec --new requires --kind and --priority" "$out" "the docs state the new flags"
contains "Scheduled work chosen by an explicit value" "$out" "the docs stop calling normal an automatic value"
contains "publish-spec publishes a ready spec, records issue: and spec_in:, posts the triage marker, moves to human:approve, and appends the close-out line" "$out" "the docs state the full route"
contains "Ready spec published; a human approves it" "$out" "the docs label the approval state"
contains "a human, through \`approve-spec\`" "$out" "the docs name the approval edge owner"
contains "approve-spec --issue N --spec F" "$(cat "$here/../README.md")" "the README names the approval command"

# dev-tools/work-queue/tests/test.sh
spec_new() { # $1 topic, $2 path
  printf -- '---\ntopic: %s\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' "$1" > "$2"
}
spec_issue() { # $1 topic
  jq -r --arg t "$1" '[.issues[] | select(.body | startswith("<!-- spec: " + $t + " -->"))] | .[0].number' "$FAKEGH_STATE"
}
close_issue_state() { # $1 issue number
  python3 - "$FAKEGH_STATE" "$1" <<'PY'
import json, sys
p, n = sys.argv[1], int(sys.argv[2])
d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == n:
        i["state"] = "CLOSED"
json.dump(d, open(p, "w"), indent=1)
PY
}

echo "T74 two open issues with the same marked body are refused"
newrepo; seed; "$queue" init >/dev/null
spec_new two-copies .ai/specs/two-copies.md
"$queue" publish-spec --spec .ai/specs/two-copies.md --new --kind kind:feature --priority priority:normal >/dev/null 2>&1
check "the first publish exits 0" "$?" "0"
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]
d = json.load(open(p))
source = next(i for i in d["issues"] if i["body"].startswith("<!-- spec: two-copies -->"))
d["issues"].append(dict(source, number=40, labels=[], comments=[]))
json.dump(d, open(p, "w"), indent=1)
PY
spec_new two-copies .ai/specs/two-copies.md
before=$(jq '.issues | length' "$FAKEGH_STATE")
out=$("$queue" publish-spec --spec .ai/specs/two-copies.md --new --kind kind:feature --priority priority:normal 2>&1); rc=$?
check "the publish exits 1" "$rc" "1"
contains "several open issues carry this spec body" "$out" "the refusal names the clash"
contains "#40" "$out" "the refusal names the extra issue"
check "no issue was created" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"
check "the frontmatter still names no issue" "$(grep -c '^issue: 0$' .ai/specs/two-copies.md)" "1"

echo "T75 a closed issue with the same marked body does not block a new issue"
newrepo; seed; "$queue" init >/dev/null
spec_new closed-copy .ai/specs/closed-copy.md
"$queue" publish-spec --spec .ai/specs/closed-copy.md --new --kind kind:feature --priority priority:normal >/dev/null 2>&1
check "the first publish exits 0" "$?" "0"
num=$(spec_issue closed-copy)
close_issue_state "$num"
spec_new closed-copy .ai/specs/closed-copy.md
before=$(jq '.issues | length' "$FAKEGH_STATE")
out=$("$queue" publish-spec --spec .ai/specs/closed-copy.md --new --kind kind:feature --priority priority:normal 2>&1); rc=$?
check "the publish exits 0" "$rc" "0"
check "a new issue was created" "$(jq '.issues | length' "$FAKEGH_STATE")" "$((before + 1))"
case "$out" in *"adopted existing issue"*) bad "no adoption line for a closed copy" "$out" ;; *) ok "no adoption line for a closed copy" ;; esac

echo "T79 an unreadable open-issue list stops the publish"
newrepo; seed; "$queue" init >/dev/null
spec_new unreadable .ai/specs/unreadable.md
before=$(jq '.issues | length' "$FAKEGH_STATE")
out=$(FAKEGH_FAIL_READS=issue-list "$queue" publish-spec --spec .ai/specs/unreadable.md --new --kind kind:feature --priority priority:normal 2>&1); rc=$?
check "the publish exits 2" "$rc" "2"
contains "could not read the open issues" "$out" "the refusal names the failed read"
check "no issue was created" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"

clear_issue_labels() { # $1 issue number
  python3 - "$FAKEGH_STATE" "$1" <<'INNER'
import json, sys
p, n = sys.argv[1], int(sys.argv[2])
d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == n:
        i["labels"] = []
json.dump(d, open(p, "w"), indent=1)
INNER
}

echo "T73 publish-spec --new adopts the open issue that carries the same marked spec"
newrepo; seed; "$queue" init >/dev/null
spec_new adopt-me .ai/specs/adopt-me.md
"$queue" publish-spec --spec .ai/specs/adopt-me.md --new --kind kind:feature --priority priority:normal >/dev/null 2>&1
check "the first publish exits 0" "$?" "0"
num=$(spec_issue adopt-me)
clear_issue_labels "$num"
spec_new adopt-me .ai/specs/adopt-me.md
before=$(jq '.issues | length' "$FAKEGH_STATE")
out=$("$queue" publish-spec --spec .ai/specs/adopt-me.md --new --kind kind:feature --priority priority:normal --dry-run 2>&1); check "the dry run exits 0" "$?" "0"
contains "would: publish .ai/specs/adopt-me.md to #$num" "$out" "the dry run names the adopted issue"
check "the dry run created no issue" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"
check "the dry run wrote no frontmatter" "$(grep -c '^issue: 0$' .ai/specs/adopt-me.md)" "1"
out=$("$queue" publish-spec --spec .ai/specs/adopt-me.md --new --kind kind:feature --priority priority:normal 2>&1); rc=$?
check "the retry exits 0" "$rc" "0"
contains "adopted existing issue #$num" "$out" "the retry names the adopted issue"
check "no second issue was created" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"
has "human:approve" "$(labels_of_issue "$num")" "the rung landed on the adopted issue"
has "kind:feature" "$(labels_of_issue "$num")" "the kind landed on the adopted issue"
has "priority:normal" "$(labels_of_issue "$num")" "the priority landed on the adopted issue"
check "the frontmatter names the adopted issue" "$(grep -c "^issue: $num$" .ai/specs/adopt-me.md)" "1"
check "the frontmatter records the body shape" "$(grep -c '^spec_in: body$' .ai/specs/adopt-me.md)" "1"
check "the triage marker posted once" "$(jq -r --argjson n "$num" '.issues[] | select(.number==$n) | [.comments[] | select(.body | startswith("<!-- triage:"))] | length' "$FAKEGH_STATE")" "1"
check "the close-out line landed once" "$(grep -c "^Issue #$num: once the plan is sealed" .ai/specs/adopt-me.md)" "1"
contains "route: human:approve" "$out" "the route report still prints"

# dev-tools/work-queue/tests/test.sh
echo "T79b a label vocabulary failure creates no issue"
newrepo; seed; "$queue" init >/dev/null
jq 'del(.labels[] | select(.name == "agent:plan"))' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
spec_new vocab-fail .ai/specs/vocab-fail.md
before=$(jq '.issues | length' "$FAKEGH_STATE")
out=$(FAKEGH_FAIL_LABEL=agent:plan FAKEGH_FAIL_LABEL_TIMES=2 "$queue" publish-spec --spec .ai/specs/vocab-fail.md --new --kind kind:feature --priority priority:high 2>&1); rc=$?
check "the publish exits 2" "$rc" "2"
contains "could not create or update label 'agent:plan'" "$out" "the error names the label"
check "no issue was created" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"

echo "T79c an adopted issue with a different kind label is refused"
newrepo; seed; "$queue" init >/dev/null
spec_new conflict .ai/specs/conflict.md
"$queue" publish-spec --spec .ai/specs/conflict.md --new --kind kind:feature --priority priority:normal >/dev/null 2>&1
check "the first publish exits 0" "$?" "0"
num=$(spec_issue conflict)
python3 - "$FAKEGH_STATE" "$num" <<'PY'
import json, sys
p, n = sys.argv[1], int(sys.argv[2])
d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == n:
        i["labels"] = ["kind:bug"]
json.dump(d, open(p, "w"), indent=1)
PY
spec_new conflict .ai/specs/conflict.md
before=$(jq '.issues | length' "$FAKEGH_STATE")
out=$("$queue" publish-spec --spec .ai/specs/conflict.md --new --kind kind:feature --priority priority:normal 2>&1); rc=$?
check "the publish exits 1" "$rc" "1"
contains "already has kind:bug" "$out" "the refusal names the existing kind"
check "no issue was created" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"
check "the frontmatter still names no issue" "$(grep -c '^issue: 0$' .ai/specs/conflict.md)" "1"

# dev-tools/work-queue/tests/test.sh
echo "T79d a dropped label reports the route retry and records the issue"
newrepo; seed; "$queue" init >/dev/null
spec_new partial-fail .ai/specs/partial-fail.md
before=$(jq '.issues | length' "$FAKEGH_STATE")
out=$(FAKEGH_DROP_LABELS=human:approve "$queue" publish-spec --spec .ai/specs/partial-fail.md --new --kind kind:feature --priority priority:high 2>&1); rc=$?
check "the publish exits 3" "$rc" "3"
contains "publish incomplete for #20: labels" "$out" "the error names the missing step"
contains "Retry: work-queue publish-spec --spec .ai/specs/partial-fail.md --issue 20 --kind kind:feature --priority priority:high" "$out" "the error names the retry command"
num=$(spec_issue partial-fail)
check "the issue exists" "$(jq '.issues | length' "$FAKEGH_STATE")" "$((before + 1))"
check "the frontmatter names the issue before labels attach" "$(grep -c "^issue: $num$" .ai/specs/partial-fail.md)" "1"
check "the frontmatter records the body shape" "$(grep -c '^spec_in: body$' .ai/specs/partial-fail.md)" "1"
out=$("$queue" publish-spec --spec .ai/specs/partial-fail.md --issue "$num" --kind kind:feature --priority priority:high 2>&1); rc=$?
check "the retry exits 0" "$rc" "0"
has "human:approve" "$(labels_of_issue "$num")" "the rung landed on retry"
has "kind:feature" "$(labels_of_issue "$num")" "the kind landed on retry"
has "priority:high" "$(labels_of_issue "$num")" "the priority landed on retry"
check "one triage marker after retry" "$(jq -r --argjson n "$num" '.issues[] | select(.number==$n) | [.comments[] | select(.body | startswith("<!-- triage:"))] | length' "$FAKEGH_STATE")" "1"
check "no spec comment posted" "$(jq -r --argjson n "$num" '.issues[] | select(.number==$n) | [.comments[] | select(.body | startswith("<!-- spec:"))] | length' "$FAKEGH_STATE")" "0"

# dev-tools/work-queue/tests/test.sh
echo "T79e the docs and README state the retry rule"
out=$("$queue" docs 2>&1)
contains "A retry adopts its open issue." "$out" "the reference names the adoption rule"
contains "recorded in the spec file before labels attach" "$out" "the reference names the write order"
readme=$(cat "$here/../README.md")
contains "is safe to retry. It adopts an open issue whose body is the same marked spec" "$readme" "the README calls the command retry safe"
contains "records the issue in the spec file before it attaches labels" "$readme" "the README names the write order"

echo "T89 revise-spec records a rejection on the file and the issue"
revise_fixture
out=$("$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason $'the  input\nmoved' 2>&1)
check "revise exits 0" "$?" "0"
contains "spec: .ai/specs/two.md" "$out" "output names the spec"
contains "gate: failed — rejected by human: the input moved" "$out" "output names the gate line"
contains "comment: posted" "$out" "output says the comment posted"
contains "route: agent:spec" "$out" "output names the route"
check "status became draft" "$(grep -c '^status: draft$' .ai/specs/two.md)" "1"
check "gate line is the rejection" "$(grep -c '^gate: failed — rejected by human: the input moved$' .ai/specs/two.md)" "1"
check "issue stayed" "$(grep -c '^issue: 2$' .ai/specs/two.md)" "1"
check "spec_in stayed" "$(grep -c '^spec_in: comment$' .ai/specs/two.md)" "1"
check "revision stayed" "$(grep -c '^revision: 2$' .ai/specs/two.md)" "1"
check "base stayed" "$(grep -c '^base: abc123$' .ai/specs/two.md)" "1"
check "touches stayed" "$(grep -c '^  - path/one.py$' .ai/specs/two.md)" "1"
check "one rejection comment" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- spec-reject:"))] | length' "$FAKEGH_STATE")" "1"
body=$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- spec-reject:"))][0].body' "$FAKEGH_STATE")
want=$'<!-- spec-reject: topic=two-transports rev=2 -->\nSpec revision 2 rejected: the input moved.\nSpec: two-transports at rev 2. The previous plan no longer applies.\n> *This was generated by AI during spec revision.*'
check "rejection comment is exact" "$body" "$want"
has "agent:spec" "$(labels_of_issue 2)" "route label landed"
hasnt "agent:plan" "$(labels_of_issue 2)" "old label cleared"
check "assignee cleared" "$(field 2 assignees)" ""
check "rejection is not a spec or triage marker" "$(jq -r '[([.issues[] | select(.number==2) | .comments[] | select(.body | startswith("<!-- spec:"))] | length), ([.issues[] | select(.number==2) | .comments[] | select(.body | startswith("<!-- triage:"))] | length)] | join(" ")' "$FAKEGH_STATE")" "1 0"

echo "T90 revise-spec names the retry command on a failed write"
revise_fixture
out=$(FAKEGH_DROP_COMMENTS=1 "$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved" 2>&1)
check "dropped comment exits 3" "$?" "3"
contains 'Retry: work-queue revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved"' "$out" "output names the retry command"
revise_fixture
chmod 444 .ai/specs/two.md
out=$("$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved" 2>&1)
check "read-only spec exits 3" "$?" "3"
contains 'Retry: work-queue revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved"' "$out" "local write failure names the retry command"
contains "drift:" "$out" "local write failure is reported as drift"
chmod 644 .ai/specs/two.md

# dev-tools/work-queue/tests/test.sh

echo "T91 revise-spec refuses a spec, reason, kind, priority, or scope it cannot demote"
revise_fixture
refuse_revise() {
  local label=$1 want=$2 spec=$3; shift 3
  local bs bf out
  bs=$(md5sum < "$FAKEGH_STATE")
  bf=$(md5sum < "$spec")
  out=$("$queue" revise-spec "$@" 2>&1)
  check "$label exits 1" "$?" "1"
  contains "$want" "$out" "$label names the cause"
  check "$label leaves the tracker" "$(md5sum < "$FAKEGH_STATE")" "$bs"
  check "$label leaves the spec" "$(md5sum < "$spec")" "$bf"
}
refuse_revise "wrong issue" "not #3" .ai/specs/two.md --issue 3 --spec .ai/specs/two.md --reason x
refuse_revise "blank reason" "must not be empty" .ai/specs/two.md --issue 2 --spec .ai/specs/two.md --reason "   "
cp .ai/specs/two.md "$tmp/two.orig"
sed 's/^status: ready$/status: draft/' .ai/specs/two.md > "$tmp/two.edit" && cp "$tmp/two.edit" .ai/specs/two.md
refuse_revise "draft status" "not 'ready'" .ai/specs/two.md --issue 2 --spec .ai/specs/two.md --reason x
cp "$tmp/two.orig" .ai/specs/two.md
sed 's/^gate: passed$/gate: failed — line: missing/' .ai/specs/two.md > "$tmp/two.edit" && cp "$tmp/two.edit" .ai/specs/two.md
refuse_revise "failed gate" "records 'gate:" .ai/specs/two.md --issue 2 --spec .ai/specs/two.md --reason x
cp "$tmp/two.orig" .ai/specs/two.md
mkdir -p docs; printf 'x\n' > docs/outside.md
refuse_revise "outside spec" "outside the specs directory" docs/outside.md --issue 2 --spec docs/outside.md --reason x
rm -f docs/outside.md
sed '/^topic:/d' .ai/specs/two.md > "$tmp/two.edit" && cp "$tmp/two.edit" .ai/specs/two.md
refuse_revise "missing topic" "no 'topic'" .ai/specs/two.md --issue 2 --spec .ai/specs/two.md --reason x
cp "$tmp/two.orig" .ai/specs/two.md
cp "$FAKEGH_STATE" "$tmp/state.orig"
jq '(.issues[] | select(.number==2) | .labels) -= ["kind:feature"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
refuse_revise "missing kind" "no kind label" .ai/specs/two.md --issue 2 --spec .ai/specs/two.md --reason x
cp "$tmp/state.orig" "$FAKEGH_STATE"
jq '(.issues[] | select(.number==2) | .labels) -= ["priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
refuse_revise "missing priority" "no priority label" .ai/specs/two.md --issue 2 --spec .ai/specs/two.md --reason x
cp "$tmp/state.orig" "$FAKEGH_STATE"

echo "T92 revise-spec dry run plans the writes and changes nothing"
revise_fixture
before_state=$(md5sum < "$FAKEGH_STATE")
before_spec=$(md5sum < .ai/specs/two.md)
out=$("$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved" --dry-run 2>&1)
check "dry run exits 0" "$?" "0"
contains "would: mark .ai/specs/two.md" "$out" "dry run names the file write"
contains "would: post rejection comment on #2" "$out" "dry run names the comment"
contains "would: move #2 to agent:spec" "$out" "dry run names the move"
check "dry run leaves the tracker" "$(md5sum < "$FAKEGH_STATE")" "$before_state"
check "dry run leaves the spec" "$(md5sum < .ai/specs/two.md)" "$before_spec"

# dev-tools/work-queue/tests/test.sh

echo "T93 revise-spec retries partial writes without duplicates"
reject_count() { jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- spec-reject:"))] | length' "$FAKEGH_STATE"; }
revise_fixture
out=$(FAKEGH_DROP_COMMENTS=1 "$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved" 2>&1)
check "dropped comment exits 3" "$?" "3"
check "file write landed first" "$(grep -c '^status: draft$' .ai/specs/two.md)" "1"
check "comment did not land" "$(reject_count)" "0"
out=$("$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved" 2>&1)
check "file-only retry exits 0" "$?" "0"
contains "comment: posted" "$out" "file-only retry posts the comment"
check "file-only retry posts one comment" "$(reject_count)" "1"
has "agent:spec" "$(labels_of_issue 2)" "file-only retry routes"
check "file-only retry clears the assignee" "$(field 2 assignees)" ""
revise_fixture
comment=$'<!-- spec-reject: topic=two-transports rev=2 -->\nSpec revision 2 rejected: the input moved.\nSpec: two-transports at rev 2. The previous plan no longer applies.\n> *This was generated by AI during spec revision.*'
marker_on 2 "$comment"
out=$("$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved" 2>&1)
check "comment-only retry exits 0" "$?" "0"
contains "comment: already present" "$out" "comment-only retry skips the comment"
check "comment-only retry marks the file" "$(grep -c '^status: draft$' .ai/specs/two.md)" "1"
check "comment-only retry keeps one comment" "$(reject_count)" "1"
has "agent:spec" "$(labels_of_issue 2)" "comment-only retry routes"
revise_fixture
"$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "first reason" >/dev/null 2>&1
before=$(md5sum < "$FAKEGH_STATE")
out=$("$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "second reason" 2>&1)
check "different reason exits 1" "$?" "1"
contains "already records" "$out" "different reason names the recorded gate"
check "different reason changes nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"
check "different reason keeps one comment" "$(reject_count)" "1"

echo "T94 revise-spec retries when the issue is already at agent:spec"
revise_fixture
jq '(.issues[] | select(.number==2) | .labels) = ((.issues[] | select(.number==2) | .labels) - ["agent:plan"] + ["agent:spec"])' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$("$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved" 2>&1)
check "move-only retry exits 0" "$?" "0"
check "move-only retry marks the file" "$(grep -c '^status: draft$' .ai/specs/two.md)" "1"
check "move-only retry posts one comment" "$(reject_count)" "1"
check "move-only retry keeps the assignee" "$(field 2 assignees)" "chew-test"
revise_fixture
jq '(.issues[] | select(.number==2) | .labels) = ((.issues[] | select(.number==2) | .labels) + ["agent:spec"])' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$("$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved" 2>&1)
check "partial-move cleanup exits 0" "$?" "0"
check "partial-move cleanup marks the file" "$(grep -c '^status: draft$' .ai/specs/two.md)" "1"
check "partial-move cleanup posts one comment" "$(reject_count)" "1"
has "agent:spec" "$(labels_of_issue 2)" "partial-move cleanup keeps agent:spec"
hasnt "agent:plan" "$(labels_of_issue 2)" "partial-move cleanup removes stale queue label"
check "partial-move cleanup keeps the assignee" "$(field 2 assignees)" "chew-test"

echo "T95 a repeat after a live claim keeps the assignee"
revise_fixture
"$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved" >/dev/null 2>&1
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
check "claim at agent:spec exits 0" "$?" "0"
check "claim assigned the issue" "$(field 2 assignees)" "chew-test"
out=$("$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved" 2>&1)
check "repeat after live claim exits 0" "$?" "0"
contains "comment: already present" "$out" "repeat sees the existing comment"
check "repeat kept the assignee" "$(field 2 assignees)" "chew-test"
check "repeat kept one comment" "$(reject_count)" "1"

echo "T96 revise-spec docs and help name the command"
out=$("$queue" --help 2>&1)
contains "revise-spec --issue N --spec PATH --reason TEXT" "$out" "the help lists revise-spec"
out=$("$queue" docs 2>&1)
contains '`revise-spec` records a human rejection of a ready spec' "$out" "the docs name the command"
contains "spec-reject:" "$out" "the docs name the rejection marker"
contains "revise-spec --issue N --spec PATH --reason TEXT" "$out" "the docs give the command line"
readme=$(cat "$here/../README.md")
contains "revise-spec --issue N --spec PATH --reason TEXT" "$readme" "the README lists revise-spec"
contains "records a human rejection of a ready spec" "$readme" "the README explains revise-spec"

echo "T97 gate_scope guards an empty path on a projected ready status"
newrepo; seed
"$queue" init >/dev/null
out=$(PYTHONPATH="$here/.." python3 -c "
from work_queue import gates
try:
    gates.gate_scope('2', projected_status='ready')
    print('no-exit')
except SystemExit as e:
    print('exit=' + str(e.code))
" 2>&1)
check "projected ready with no path exits 1" "$(printf '%s\n' "$out" | grep '^exit=' | tail -1)" "exit=1"
contains "already has a ready spec; publish it and record a human approval instead" "$out" "projected ready names no empty path"

echo "T79 url prints the canonical issue URL"
newrepo; seed
before=$(cat "$FAKEGH_STATE")
out=$("$queue" url --issue 2 2>"$tmp/err"); check "url exits 0" "$?" "0"
check "url prints the issue URL" "$out" "https://github.com/o/r/issues/2"
check "url writes nothing" "$(cat "$FAKEGH_STATE")" "$before"
out=$("$queue" url --issue abc 2>&1); check "non-numeric issue exits 1" "$?" "1"
contains "usage: work-queue url --issue N" "$out" "usage line names the command"
out=$("$queue" url 2>&1); check "missing issue exits 1" "$?" "1"
out=$(FAKEGH_NO_REPO=1 "$queue" url --issue 2 2>&1); check "no repo exits 2" "$?" "2"
out=$("$queue" docs 2>&1); contains "url --issue N" "$out" "url is listed in docs"


echo "T98 project backend selection and config"
newrepo; seed
"$queue" init >/dev/null
out=$(QUEUE_TRACKER=github-project QUEUE_PROJECT_NUMBER=7 "$queue" list --stage agent:plan 2>&1)
check "missing owner exits 2" "$?" "2"
contains "QUEUE_PROJECT_OWNER" "$out" "missing owner names the variable"
out=$(QUEUE_TRACKER=github-project QUEUE_PROJECT_OWNER=example-org QUEUE_PROJECT_NUMBER=7 \
  FAKEGH_SCOPES="repo,project" "$queue" search --query two 2>&1)
check "project backend delegates a read" "$?" "0"
contains "scope: two transports" "$out" "delegated read finds the issue"
out=$(QUEUE_TRACKER=no-such-backend "$queue" list --stage agent:plan 2>&1)
check "unknown backend exits 2" "$?" "2"
contains "github-project" "$out" "unknown backend message lists the new name"


echo "T99 list JSON carries board keys only in project mode"
newrepo; seed; "$queue" init >/dev/null
jq '.issues[1].labels = ["agent:plan","kind:feature","priority:normal"] | .project = {"items": {"2": {"item_id": "PVTI_2", "status": "Agent: Plan", "estimate": 3, "release": "2026-01-15", "assignees": []}}}' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
proj() { QUEUE_TRACKER=github-project QUEUE_PROJECT_OWNER=example-org QUEUE_PROJECT_NUMBER=7 FAKEGH_SCOPES="repo,project" "$@"; }
out=$(proj "$queue" list --stage agent:plan --json 2>&1)
check "project list exits 0" "$?" "0"
contains '"status":"Agent: Plan"' "$out" "board status in JSON"
contains '"estimate":3' "$out" "estimate in JSON"
contains '"release":"2026-01-15"' "$out" "release in JSON"
out=$(proj "$queue" list --stage agent:plan 2>&1)
check "project text list exits 0" "$?" "0"
contains "scope: two transports" "$out" "text list still prints the frontier row"
out=$(env -u QUEUE_TRACKER "$queue" list --stage agent:plan --json 2>&1)
case "$out" in *'"status"'*) bad "issue mode JSON has no board keys" "$out" ;; *) ok "issue mode JSON has no board keys" ;; esac


echo "T100 move and claim mirror to the board"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .ai/plans/2026-01-01-x
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/00-index.md
(cd .ai/plans/2026-01-01-x && sha256sum 00-index.md > SEAL.sha256)
jq '.issues[1].labels = ["agent:plan","kind:feature","priority:normal"] | .project = {"items": {"2": {"item_id": "PVTI_2", "status": "Agent: Plan", "estimate": 3, "release": "2026-01-15", "assignees": []}}}' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
proj() { QUEUE_TRACKER=github-project QUEUE_PROJECT_OWNER=example-org QUEUE_PROJECT_NUMBER=7 FAKEGH_SCOPES="repo,project" "$@"; }
board_field() { jq -r --argjson n "$1" --arg f "$2" '.project.items[$n | tostring] | .[$f] // empty | tostring' "$FAKEGH_STATE"; }
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n' > .ai/specs/two.md
marker_on 2 '<!-- spec: two-transports -->'
approval_on 2 .ai/specs/two.md
proj "$queue" move --issue 2 --to agent:build --plan .ai/plans/2026-01-01-x/00-index.md >/dev/null 2>&1
check "project move exits 0" "$?" "0"
check "board status follows the move" "$(board_field 2 status)" "Agent: Build"
check "estimate stays untouched" "$(board_field 2 estimate)" "3"
proj "$queue" claim --stage agent:build --issue 2 >/dev/null 2>&1
check "project claim exits 0" "$?" "0"
check "board assignee follows the claim" "$(board_field 2 assignees)" '["chew-test"]'
rm .ai/specs/two.md
before=$(jq -c .project "$FAKEGH_STATE")
proj "$queue" move --issue 2 --to agent:spec --dry-run >/dev/null 2>&1
check "dry move exits 0" "$?" "0"
check "dry move writes no board state" "$(jq -c .project "$FAKEGH_STATE")" "$before"
out=$(FAKEGH_FAIL_PROJECT=1 proj "$queue" move --issue 2 --to agent:spec 2>&1)
check "failed board write exits 3" "$?" "3"
contains "board sync failed for #2" "$out" "failure names the issue"
contains "work-queue move --issue 2 --to agent:spec" "$out" "failure names the repair command"
has "agent:spec" "$(labels_of_issue 2)" "issue write landed before the board failure"
check "board status keeps the old value" "$(board_field 2 status)" "Agent: Build"


echo "T101 project preflight checks config and scope"
newrepo; seed; "$queue" init >/dev/null
out=$(QUEUE_TRACKER=github-project QUEUE_PROJECT_OWNER=example-org QUEUE_PROJECT_NUMBER=7 \
  FAKEGH_SCOPES="repo,read:org" "$queue" list --stage agent:plan 2>&1)
check "missing project scope exits 2" "$?" "2"
contains "project scope" "$out" "refusal names the missing scope"
out=$(QUEUE_TRACKER=github-project QUEUE_PROJECT_OWNER=example-org QUEUE_PROJECT_NUMBER=7 \
  FAKEGH_SCOPES="repo,project" "$queue" list --stage agent:plan 2>&1)
check "project scope passes preflight" "$?" "0"
out=$(env -u QUEUE_TRACKER -u FAKEGH_SCOPES "$queue" list --stage agent:plan 2>&1)
check "issue mode needs no project config" "$?" "0"

echo "T102 a board reply without a data key is a failed read"
newrepo; seed; "$queue" init >/dev/null
out=$(QUEUE_TRACKER=github-project QUEUE_PROJECT_OWNER=example-org QUEUE_PROJECT_NUMBER=7 \
  FAKEGH_SCOPES="repo,project" FAKEGH_NO_DATA=1 "$queue" list --stage agent:plan --json 2>&1)
check "no data reply exits 2" "$?" "2"
contains "could not read the project board for #1" "$out" "read failure is reported for the first issue"

echo "T102b the flat item shape still parses"
newrepo; seed; "$queue" init >/dev/null
jq '.issues[1].labels = ["agent:plan","kind:feature","priority:normal"] | .project = {"items": {"2": {"item_id": "PVTI_2", "status": "Agent: Plan", "estimate": 3, "release": "2026-01-15", "assignees": []}}}' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$(QUEUE_TRACKER=github-project QUEUE_PROJECT_OWNER=example-org QUEUE_PROJECT_NUMBER=7 FAKEGH_SCOPES="repo,project" FAKEGH_FLAT_ITEM=1 "$queue" list --stage agent:plan --json 2>&1)
check "flat item shape list exits 0" "$?" "0"
contains '"status":"Agent: Plan"' "$out" "flat item shape still reads the status"
contains '"estimate":3' "$out" "flat item shape still reads the estimate"
contains '"release":"2026-01-15"' "$out" "flat item shape still reads the release"

echo "T103 board mutations use the real project id and the issue node id"
newrepo; seed; "$queue" init >/dev/null
jq '.project = {"id": "PVT_real_99", "items": {}}' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
mkdir -p .ai/plans/2026-01-01-x
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/00-index.md
(cd .ai/plans/2026-01-01-x && sha256sum 00-index.md > SEAL.sha256)
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n' > .ai/specs/two.md
marker_on 2 '<!-- spec: two-transports -->'
approval_on 2 .ai/specs/two.md
proj "$queue" move --issue 2 --to agent:build --plan .ai/plans/2026-01-01-x/00-index.md >/dev/null 2>&1
check "project move exits 0" "$?" "0"
check "addItem used the real project id" "$(jq -r '.project.mutations[0].projectId' "$FAKEGH_STATE")" "PVT_real_99"
check "addItem used the issue node id" "$(jq -r '.project.mutations[0].contentId' "$FAKEGH_STATE")" "900002"
check "setStatus used the real project id" "$(jq -r '.project.mutations[1].projectId' "$FAKEGH_STATE")" "PVT_real_99"

echo "T104 the project scope check needs the exact project scope token"
newrepo; seed; "$queue" init >/dev/null
out=$(QUEUE_TRACKER=github-project QUEUE_PROJECT_OWNER=example-org QUEUE_PROJECT_NUMBER=7 \
  FAKEGH_SCOPES="repo,read:project" "$queue" list --stage agent:plan 2>&1)
check "read:project alone exits 2" "$?" "2"
contains "project scope" "$out" "refusal names the missing scope"
out=$(env -u FAKEGH_SCOPES QUEUE_TRACKER=github-project QUEUE_PROJECT_OWNER=example-org QUEUE_PROJECT_NUMBER=7 \
  "$queue" list --stage agent:plan 2>&1)
check "no scope line exits 2" "$?" "2"
contains "project scope" "$out" "refusal names the missing scope"

echo "T105 repair commands are rerunnable per target label"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/good.md
marker_on 2 '<!-- spec: two-transports -->

## Problem Statement
x'
approval_on 2 .ai/specs/good.md
out=$(FAKEGH_FAIL_PROJECT=1 proj "$queue" move --issue 2 --to agent:plan --spec .ai/specs/good.md 2>&1)
check "agent:plan repair exits 3" "$?" "3"
contains "work-queue move --issue 2 --to agent:plan --spec " "$out" "agent:plan repair carries the spec path"
contains "good.md" "$out" "agent:plan repair names the spec file"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .ai/plans/2026-01-01-x
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/00-index.md
(cd .ai/plans/2026-01-01-x && sha256sum 00-index.md > SEAL.sha256)
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n' > .ai/specs/two.md
marker_on 2 '<!-- spec: two-transports -->'
approval_on 2 .ai/specs/two.md
out=$(FAKEGH_FAIL_PROJECT=1 proj "$queue" move --issue 2 --to agent:build --plan .ai/plans/2026-01-01-x/00-index.md 2>&1)
check "agent:build repair exits 3" "$?" "3"
contains "work-queue move --issue 2 --to agent:build --plan " "$out" "agent:build repair carries the plan index"
contains "00-index.md" "$out" "agent:build repair names the plan index"
out=$(FAKEGH_FAIL_PROJECT=1 proj "$queue" move --issue 2 --to human:triage --reason "no artefact" 2>&1)
check "human repair exits 3" "$?" "3"
contains '--reason "board sync repair"' "$out" "human repair names the reason"

echo "T106 assignee repair matches the trigger"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .ai/plans/2026-01-01-x
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/00-index.md
(cd .ai/plans/2026-01-01-x && sha256sum 00-index.md > SEAL.sha256)
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n' > .ai/specs/two.md
marker_on 2 '<!-- spec: two-transports -->'
approval_on 2 .ai/specs/two.md
jq '.issues[1].labels = ["agent:build","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$(FAKEGH_FAIL_PROJECT=1 proj "$queue" claim --stage agent:build --issue 2 2>&1)
check "claim repair exits 3" "$?" "3"
contains "work-queue claim --stage agent:build --issue 2" "$out" "add_assignee failure names the claim command"
newrepo; seed; "$queue" init >/dev/null
jq '.issues[1].labels = ["agent:build","kind:feature","priority:normal"] | .issues[1].assignees = ["chew-test"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$(FAKEGH_FAIL_PROJECT=1 proj "$queue" release --issue 2 --reason done 2>&1)
check "release repair exits 3" "$?" "3"
contains "work-queue release --issue 2 --reason done" "$out" "remove_assignee failure names the original command"
echo "T106b a board with no Assignees field still syncs assignees by ensuring the item"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .ai/plans/2026-01-01-x
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/00-index.md
(cd .ai/plans/2026-01-01-x && sha256sum 00-index.md > SEAL.sha256)
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n' > .ai/specs/two.md
marker_on 2 '<!-- spec: two-transports -->'
approval_on 2 .ai/specs/two.md
jq '.project = {"id": "PVT_1", "items": {}, "fields": [{"id": "PVTF_status", "name": "Status", "options": [{"id": "opt_build", "name": "Agent: Build"}]}]} | .issues[1].labels = ["agent:build","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$(proj "$queue" claim --stage agent:build --issue 2 2>&1)
check "missing Assignees field claim exits 0" "$?" "0"
check "board item created without an Assignees field" "$(board_field 2 item_id)" "PVTI_2"
check "board assignees mirror the claim without a field" "$(board_field 2 assignees)" '["chew-test"]'
check "no assignees field-value mutation was sent" "$(jq '[.project.mutations[]? | select(.operation=="setAssignees")] | length' "$FAKEGH_STATE")" "0"

echo "T107 the token scope check reads the real gh auth shape"
# fake_gh now emits the real form (an indented bullet, each scope quoted
# alone), so every project test above proves that form end to end. The
# comma-joined single-quote form stays tested here because the parser
# supports both shapes.
out=$(PYTHONPATH="$here/.." python3 - <<'PY'
from work_queue.project import scopes_tokens
real = "  - Token scopes: 'repo', 'project'"
joined = "Token scopes: 'repo,project'"
read_only = "    Token scopes: 'repo', 'read:project'"
print("real:" + ",".join(scopes_tokens(real) or []))
print("joined:" + ",".join(scopes_tokens(joined) or []))
print("readtokens:" + ",".join(scopes_tokens(read_only) or []))
print("readexact:" + str("project" in (scopes_tokens(read_only) or [])))
print("none:" + str(scopes_tokens("no scope line here")))
print("dash:" + ",".join(scopes_tokens("- Token scopes: 'project'") or []))
print("bare:" + ",".join(scopes_tokens("Token scopes: repo, project") or []))
PY
)
check "real gh bullet shape gives exact scopes" "$(printf '%s\n' "$out" | grep '^real:')" "real:repo,project"
check "comma-joined quoted shape still parses" "$(printf '%s\n' "$out" | grep '^joined:')" "joined:repo,project"
check "indented read:project stays its own token" "$(printf '%s\n' "$out" | grep '^readtokens:')" "readtokens:repo,read:project"
check "read:project alone is not the exact project scope" "$(printf '%s\n' "$out" | grep '^readexact:')" "readexact:False"
check "no scope line gives no tokens" "$(printf '%s\n' "$out" | grep '^none:')" "none:None"
check "dash marker line gives the exact scope" "$(printf '%s\n' "$out" | grep '^dash:')" "dash:project"
check "unquoted scope list still parses" "$(printf '%s\n' "$out" | grep '^bare:')" "bare:repo,project"

echo "T108 status repair uses the resolved plan index and never invents a path"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .ai/plans/2026-01-01-x .ai/specs
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/INDEX.md
printf -- '---\ntopic: issueless\nstatus: ready\ngate: passed\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/issueless.md
out=$(QUEUE_PLAN_INDEX=INDEX.md PYTHONPATH="$here/.." python3 - <<'PY'
from work_queue.project import status_repair
print("PLAN:" + status_repair(2, "agent:build"))
print("SPEC:" + status_repair(2, "agent:plan"))
print("BUILDNONE:" + status_repair(7, "agent:build"))
print("SPECRETURN:" + status_repair(2, "agent:spec"))
PY
)
contains "--plan " "$out" "resolved plan repair carries the plan index flag"
contains "INDEX.md" "$out" "resolved plan repair uses the configured index name"
contains "--spec <original spec path>" "$out" "unresolved spec repair names the required flag without a path"
contains "--outside-reason <reason>" "$out" "unresolved spec repair names the outside-spec flag"
contains "with --plan <original plan index path>" "$out" "unresolved plan repair names the required flag without a path"
contains "SPECRETURN:work-queue move --issue 2 --to agent:spec" "$out" "agent:spec repair stays the plain rerunnable move"
case "$out" in *"00-index.md"*) bad "custom index repair never hardcodes 00-index.md" "$out" ;; *) ok "custom index repair never hardcodes 00-index.md" ;; esac
case "$out" in *".ai/specs/"*) bad "unresolved spec repair invents no specs path" "$out" ;; *) ok "unresolved spec repair invents no specs path" ;; esac
hasnt "issueless.md" "$out" "issue-less spec path is not invented"

echo "T108b a spec outside the specs dir repairs in words"
newrepo; seed; "$queue" init >/dev/null
mkdir -p elsewhere
printf -- '---\ntopic: t\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > elsewhere/outside.md
marker_on 2 '<!-- spec: t -->'
approval_on 2 elsewhere/outside.md
out=$(FAKEGH_FAIL_PROJECT=1 proj "$queue" move --issue 2 --to agent:plan --spec elsewhere/outside.md --outside-reason "kept elsewhere" 2>&1)
check "outside spec board failure exits 3" "$?" "3"
contains "--spec <original spec path>" "$out" "outside spec repair asks for the original spec path"
contains "--outside-reason <reason>" "$out" "outside spec repair names the outside-reason flag"

echo "T108c a custom plan index repairs with that index name"
newrepo; seed; "$queue" init >/dev/null
mkdir -p docs/specs docs/plans/x
printf -- '---\ntopic: t\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > docs/specs/t.md
printf -- '---\nissue: 2\n---\n\n# plan\n' > docs/plans/x/INDEX.md
(cd docs/plans/x && sha256sum INDEX.md > SEAL.txt)
marker_on 2 '<!-- spec: t -->'
approval_on 2 docs/specs/t.md
export QUEUE_SPECS_DIR=docs/specs QUEUE_PLANS_DIR=docs/plans QUEUE_PLAN_INDEX=INDEX.md QUEUE_SEAL_FILE=SEAL.txt
proj "$queue" move --issue 2 --to agent:plan --spec docs/specs/t.md >/dev/null 2>&1
out=$(FAKEGH_FAIL_PROJECT=1 proj "$queue" move --issue 2 --to agent:build --plan docs/plans/x/INDEX.md 2>&1)
check "custom index board failure exits 3" "$?" "3"
contains "--plan " "$out" "custom index repair carries the plan flag"
contains "INDEX.md" "$out" "custom index repair names INDEX.md"
case "$out" in *"00-index.md"*) bad "custom index repair never emits 00-index.md" "$out" ;; *) ok "custom index repair never emits 00-index.md" ;; esac
unset QUEUE_SPECS_DIR QUEUE_PLANS_DIR QUEUE_PLAN_INDEX QUEUE_SEAL_FILE

echo "T109 assignee removal repair never names the claim command and never joins raw argv"
out=$(PYTHONPATH="$here/.." python3 - <<'PY'
import sys
from work_queue.project import GitHubProjectTracker
class Inner:
    def __init__(self, issue):
        self._issue = issue
    def get_issue(self, number):
        return self._issue
def repair(argv, issue):
    sys.argv = ["work-queue"] + argv
    tracker = object.__new__(GitHubProjectTracker)
    tracker._inner = Inner(issue)
    return tracker.remove_repair_for(2)
print("CLAIM:" + repair(["claim", "--stage", "agent:build", "--issue", "2"], {"state": "open", "labels": ["agent:build"]}))
print("RELEASE:" + repair(["release", "--issue", "2", "--reason", "done now"], {"state": "open", "labels": ["agent:build"]}))
print("CLOSEFB:" + repair([], {"state": "closed", "labels": []}))
print("PARKFB:" + repair(["bogus"], {"state": "open", "labels": ["human:triage"]}))
print("RELFB:" + repair([], {"state": "open", "labels": ["agent:build"]}))
PY
)
claimline=$(printf '%s\n' "$out" | grep '^CLAIM:' || true)
releaseline=$(printf '%s\n' "$out" | grep '^RELEASE:' || true)
closefb=$(printf '%s\n' "$out" | grep '^CLOSEFB:' || true)
parkfb=$(printf '%s\n' "$out" | grep '^PARKFB:' || true)
relfb=$(printf '%s\n' "$out" | grep '^RELFB:' || true)
contains "without re-adding the removed assignee" "$claimline" "lost-cleanup repair warns against re-adding"
contains "lost-race cleanup" "$claimline" "lost-cleanup repair says why"
hasnt "work-queue claim" "$out" "removal repair never names the claim command"
contains "work-queue release --issue 2 --reason 'done now'" "$releaseline" "known removing command keeps its shell quoting"
contains "re-run the original removing command for #2 with its original arguments" "$out" "fallback repair is the words form"
contains "(close needs --issue and --reason)" "$closefb" "close fallback names every required flag"
contains "(park needs --issue, --to and --reason" "$parkfb" "park fallback names every required flag"
contains "(release needs --issue and --reason; move needs --issue and --to" "$relfb" "release and move fallback names every required flag"
hasnt "work-queue close" "$closefb" "close fallback emits no broken close command"
hasnt "work-queue park" "$parkfb" "park fallback emits no broken park command"
hasnt "work-queue release" "$relfb" "release fallback emits no broken release command"

echo "T110 claim is the first board touch for a fresh issue with no board item"
newrepo; seed; "$queue" init >/dev/null
jq '.issues[1].labels = ["agent:build","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
mkdir -p .ai/plans/2026-01-01-x
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/00-index.md
(cd .ai/plans/2026-01-01-x && sha256sum 00-index.md > SEAL.sha256)
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n' > .ai/specs/two.md
marker_on 2 '<!-- spec: two-transports -->'
approval_on 2 .ai/specs/two.md
check "no board item exists before the claim" "$(jq '.project.items | length' "$FAKEGH_STATE" 2>/dev/null || echo 0)" "0"
rm -f "$tmp/gh.log"
out=$(FAKEGH_LOG="$tmp/gh.log" proj "$queue" claim --stage agent:build --issue 2 2>&1)
check "claim exits 0" "$?" "0"
check "board item exists after the claim" "$(board_field 2 item_id)" "PVTI_2"
check "board assignees show the claim login" "$(board_field 2 assignees)" '["chew-test"]'
check "issue assignee is the claim login" "$(field 2 assignees)" "chew-test"
check "the only board mutation is addItem" "$(jq -r '[.project.mutations[].operation] | join(",")' "$FAKEGH_STATE")" "addItem"
check "no assignees field-value mutation was sent" "$(jq '[.project.mutations[]? | select(.operation=="setAssignees")] | length' "$FAKEGH_STATE")" "0"

echo "T111 ITEM_QUERY selects field names through the ProjectV2Field fragment"
out=$(PYTHONPATH="$here/.." python3 - <<'PY' 2>&1
import re

from work_queue.project import ITEM_QUERY

query = re.sub(r"\s+", " ", ITEM_QUERY)
needles = [
    "... on ProjectV2ItemFieldSingleSelectValue { name optionId field { ... on ProjectV2Field { name } } }",
    "... on ProjectV2ItemFieldNumberValue { number field { ... on ProjectV2Field { name } } }",
    "... on ProjectV2ItemFieldTextValue { text field { ... on ProjectV2Field { name } } }",
]
missing = [needle for needle in needles if needle not in query]
if missing:
    print("missing nested selections:", missing)
    raise SystemExit(1)
print("all three nested selections present")
PY
)
check "all three value fragments nest the field fragment" "$?" "0"
contains "all three nested selections present" "$out" "the check names the nested selections"

echo "T112 every declared variable in a board mutation is used in its body"
out=$(PYTHONPATH="$here/.." python3 - <<'PY' 2>&1
import re

from work_queue.project import ADD_ITEM_QUERY, SET_STATUS_QUERY

try:
    from work_queue.project import SET_ASSIGNEES_QUERY
except ImportError:
    SET_ASSIGNEES_QUERY = None

candidates = [
    ("ADD_ITEM_QUERY", ADD_ITEM_QUERY),
    ("SET_STATUS_QUERY", SET_STATUS_QUERY),
    ("SET_ASSIGNEES_QUERY", SET_ASSIGNEES_QUERY),
]
queries = [(name, query) for name, query in candidates if query is not None]
failures = []
for name, query in queries:
    header_start = query.index("(")
    header_end = query.index(")", header_start)
    declared = re.findall(r"\$([A-Za-z_][A-Za-z0-9_]*)\s*:", query[header_start:header_end + 1])
    body = query[header_end + 1:]
    unused = [var for var in declared if ("$" + var) not in body]
    if unused:
        failures.append(f"{name} declares unused {unused}")
if failures:
    print("; ".join(failures))
    raise SystemExit(1)
checked = ", ".join(name for name, _ in queries)
print(f"every declared variable is used in: {checked}")
PY
)
check "no board mutation declares an unused variable" "$?" "0"
contains "every declared variable is used in: ADD_ITEM_QUERY, SET_STATUS_QUERY" "$out" "the check names the checked mutations"

echo "T113 sync-spec rewrites a body-published spec body"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: fresh\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nold name\n\n## Success Criteria\nx\n' > .ai/specs/fresh.md
"$queue" publish-spec --spec .ai/specs/fresh.md --new --kind kind:bug --priority priority:normal >/dev/null 2>&1
check "publish exits 0" "$?" "0"
labels_before=$(labels_of_issue 20)
printf -- '---\ntopic: fresh\nstatus: ready\ngate: passed\nissue: 20\nspec_in: body\nrevision: 1\nbase: abc123\n---\n\n## Problem Statement\nnew name\n\n\n\n## Detail\nmore\n\n## Further Notes\n\nIssue #20: once the plan is sealed, run work-queue move --issue 20 --to agent:build --plan <plan dir>/00-index.md\n' > .ai/specs/fresh.md
out=$("$queue" sync-spec --spec .ai/specs/fresh.md 2>&1)
check "sync exits 0" "$?" "0"
contains "synced #20" "$out" "the sync is printed"
contains "new name" "$(field 20 body)" "the body carries the amendment"
check "the marker is the first line" "$(field 20 body | head -1)" "<!-- spec: fresh -->"
want_body=$'<!-- spec: fresh -->\n\n\n## Problem Statement\nnew name\n\n\n\n## Detail\nmore'
check "the synced body is exact" "$(field 20 body)" "$want_body"
case "$(field 20 body)" in *$'new name\n\n\n\n## Detail'*) ok "the three blank lines survive" ;; *) bad "the three blank lines survive" "$(field 20 body)" ;; esac
check "no empty Further Notes heading remains" "$(jq -r '.issues[] | select(.number==20) | .body' "$FAKEGH_STATE" | grep -c '## Further Notes')" "0"
check "the close-out line stays out" "$(jq -r '.issues[] | select(.number==20) | .body' "$FAKEGH_STATE" | grep -c 'once the plan is sealed')" "0"
check "labels are unchanged" "$(labels_of_issue 20)" "$labels_before"
before=$(field 20 body)
out=$("$queue" sync-spec --spec .ai/specs/fresh.md 2>&1)
check "a repeat sync exits 0" "$?" "0"
contains "already synced #20" "$out" "the repeat is a no-op"
check "the repeat body is unchanged" "$(field 20 body)" "$before"
echo "T113b sync-spec posts a new marked comment for a comment-published spec"
printf -- '---\ntopic: two\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\n---\n\n## Problem Statement\nchanged\n\n## Success Criteria\nx\n' > .ai/specs/two.md
before2=$(field 2 body)
labels_before2=$(labels_of_issue 2)
comments_before2=$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")
out=$("$queue" sync-spec --spec .ai/specs/two.md 2>&1)
check "the comment sync exits 0" "$?" "0"
contains "synced #2" "$out" "the comment sync is printed"
contains "spec_in: comment" "$out" "the sync names the comment shape"
check "the body is untouched" "$(field 2 body)" "$before2"
check "labels are unchanged" "$(labels_of_issue 2)" "$labels_before2"
check "one comment was posted" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$((comments_before2 + 1))"
newest=$(last_comment 2)
check "the marker is the first line" "$(printf '%s' "$newest" | head -1)" "<!-- spec: two -->"
contains "changed" "$newest" "the newest comment carries the amendment"
out=$("$queue" sync-spec --spec .ai/specs/two.md 2>&1)
check "a repeat comment sync exits 0" "$?" "0"
contains "already synced #2" "$out" "the repeat is a no-op"
check "the repeat posts nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$((comments_before2 + 1))"
echo "T113c a spec with no issue is refused"
printf -- '---\ntopic: fresh\nstatus: ready\ngate: passed\nissue: 0\nspec_in: body\n---\n\n## Problem Statement\nchanged\n\n## Success Criteria\nx\n' > .ai/specs/noissue.md
out=$("$queue" sync-spec --spec .ai/specs/noissue.md 2>&1)
check "the no-issue refusal exits 1" "$?" "1"
contains "names no issue" "$out" "the refusal names the missing issue"
echo "T113d an oversize body is refused whole"
{ printf -- '---\ntopic: big\nstatus: ready\ngate: passed\nissue: 20\nspec_in: body\n---\n\n## Problem Statement\n'; head -c 70000 /dev/zero | tr '\0' 'x'; printf '\n'; } > .ai/specs/big.md
out=$("$queue" sync-spec --spec .ai/specs/big.md 2>&1)
check "the oversize sync exits 1" "$?" "1"
contains "65536" "$out" "the refusal names the limit"
check "the prior body is untouched" "$(field 20 body)" "$before"

echo "T114 sync-spec dry run, location, and tracker failures"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: fresh\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nold name\n\n## Success Criteria\nx\n' > .ai/specs/fresh.md
"$queue" publish-spec --spec .ai/specs/fresh.md --new --kind kind:bug --priority priority:normal >/dev/null 2>&1
printf -- '---\ntopic: fresh\nstatus: ready\ngate: passed\nissue: 20\nspec_in: body\nrevision: 1\nbase: abc123\n---\n\n## Problem Statement\nnew name\n' > .ai/specs/fresh.md
before=$(field 20 body)
out=$("$queue" sync-spec --spec .ai/specs/fresh.md --dry-run 2>&1)
check "the dry run exits 0" "$?" "0"
contains "would: sync #20" "$out" "the dry run prints the sync"
check "the dry run writes nothing" "$(field 20 body)" "$before"
cp .ai/specs/fresh.md outside.md
out=$("$queue" sync-spec --spec outside.md 2>&1)
check "an outside spec exits 1" "$?" "1"
contains "outside the specs directory" "$out" "the refusal names the location rule"
out=$("$queue" sync-spec --spec outside.md --outside-reason "test fixture" 2>&1)
check "an outside spec with a reason syncs" "$?" "0"
contains "new name" "$(field 20 body)" "the reason path syncs the body"
printf -- '---\ntopic: fresh\nstatus: ready\ngate: passed\nissue: 20\nspec_in: body\nrevision: 1\nbase: abc123\n---\n\n## Problem Statement\nthird name\n' > .ai/specs/fresh.md
FAKEGH_NO_REPO=1 "$queue" sync-spec --spec .ai/specs/fresh.md >/dev/null 2>&1
check "no tracker exits 2" "$?" "2"
FAKEGH_DROP_BODY=1 "$queue" sync-spec --spec .ai/specs/fresh.md >/dev/null 2>&1
check "a dropped write exits 3" "$?" "3"

# dev-tools/work-queue/tests/test.sh

echo "T115 gate_unblocked refuses a linked blocker"
newrepo; seed; "$queue" init >/dev/null
gate_probe() {
  # The probe calls the gate directly, skipping the CLI preflight that resolves the repo slug.
  # GH_REPO names the fake repo so the linked-blocker api path has the same slug the CLI resolves.
  GH_REPO=o/r PYTHONPATH="$here/.." python3 - "$1" <<'PY' 2>&1
import sys
from work_queue import gates
try:
    gates.gate_unblocked(sys.argv[1])
    print("passed")
except SystemExit as e:
    print("exit=" + str(e.code))
PY
}
out=$(gate_probe 3)
check "an open linked blocker exits 1" "$(printf '%s\n' "$out" | grep -c '^exit=1$')" "1"
contains "#3 is blocked by open work: #2" "$out" "the refusal names the blocker"
out=$(gate_probe 2)
check "an issue with no blocker passes" "$out" "passed"
jq '(.issues[] | select(.number==2)).blocked_by = [1]' "$FAKEGH_STATE" > "$tmp/s.edit" && cp "$tmp/s.edit" "$FAKEGH_STATE"
out=$(gate_probe 2)
contains "#2 is blocked by open work: #1" "$out" "a linked edge counts"
out=$(FAKEGH_FAIL_READS=issue-list gate_probe 3)
contains "exit=2" "$out" "a failed open-issue read exits 2"
contains "could not read the open issues" "$out" "the failure names the read"

# dev-tools/work-queue/tests/test.sh

echo "T116 move to the spec rung refuses a blocked issue"
newrepo; seed; "$queue" init >/dev/null
before=$(labels_of_issue 3)
out=$("$queue" move --issue 3 --to agent:spec 2>&1)
check "spec rung exits 1" "$?" "1"
contains "#3 is blocked by open work: #2" "$out" "the spec refusal names the blocker"
check "no label landed" "$(labels_of_issue 3)" "$before"
out=$("$queue" move --issue 3 --to agent:spec --dry-run 2>&1)
check "spec dry run exits 1" "$?" "1"
contains "#3 is blocked by open work: #2" "$out" "the dry run names the blocker"
check "the dry run leaves the labels" "$(labels_of_issue 3)" "$before"
jq '(.issues[] | select(.number==2)).state = "CLOSED"' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$("$queue" move --issue 3 --to agent:spec 2>&1)
check "a closed blocker lets the move pass" "$?" "0"
has "agent:spec" "$(labels_of_issue 3)" "the label landed after the blocker closed"

# dev-tools/work-queue/tests/test.sh

echo "T117 move to the plan rung refuses a blocked issue"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: blocked-slice\nstatus: ready\ngate: passed\nissue: 3\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/blocked.md
marker_on 3 '<!-- spec: blocked-slice -->

## Problem Statement
x'
out=$("$queue" move --issue 3 --to agent:plan --spec .ai/specs/blocked.md 2>&1)
check "plan rung exits 1" "$?" "1"
contains "#3 is blocked by open work: #2" "$out" "the plan refusal names the blocker"
hasnt "agent:plan" "$(labels_of_issue 3)" "the plan label did not land"
out=$("$queue" move --issue 3 --to agent:plan --spec .ai/specs/blocked.md --dry-run 2>&1)
check "plan dry run exits 1" "$?" "1"
contains "#3 is blocked by open work: #2" "$out" "the dry run names the blocker"

# dev-tools/work-queue/tests/test.sh

echo "T118 a linked blocker holds the rung until it closes"
newrepo; seed; "$queue" init >/dev/null
"$queue" link --issue 5 --blocked-by 2 >/dev/null 2>&1
out=$("$queue" move --issue 5 --to agent:spec 2>&1)
check "linked blocker exits 1" "$?" "1"
contains "#5 is blocked by open work: #2" "$out" "the refusal names the linked blocker"
hasnt "agent:spec" "$(labels_of_issue 5)" "no label lands on the linked refusal"
before=$(labels_of_issue 5)
out=$("$queue" move --issue 5 --to agent:spec --dry-run 2>&1)
check "linked dry run exits 1" "$?" "1"
out=$(FAKEGH_FAIL_READS=dependencies "$queue" move --issue 5 --to agent:spec 2>&1)
check "failed linked read exits 2" "$?" "2"
contains "could not read the linked blockers of #5" "$out" "the failure names the linked read"
check "the failed read writes nothing" "$(labels_of_issue 5)" "$before"
jq '(.issues[] | select(.number==2)).state = "CLOSED"' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$("$queue" move --issue 5 --to agent:spec 2>&1)
check "a closed linked blocker passes" "$?" "0"
has "agent:spec" "$(labels_of_issue 5)" "the label lands after the linked blocker closes"

# dev-tools/work-queue/tests/test.sh

echo "T119 publish-spec refuses a blocked issue"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: blocked-slice\nstatus: ready\ngate: passed\nissue: 3\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/blocked.md
before=$(md5sum < "$FAKEGH_STATE")
before_spec=$(md5sum < .ai/specs/blocked.md)
out=$("$queue" publish-spec --spec .ai/specs/blocked.md --issue 3 2>&1)
check "publish exits 1" "$?" "1"
contains "#3 is blocked by open work: #2" "$out" "the publish refusal names the blocker"
out=$("$queue" publish-spec --spec .ai/specs/blocked.md --issue 3 --dry-run 2>&1)
check "publish dry run exits 1" "$?" "1"
check "the publish leaves the tracker" "$(md5sum < "$FAKEGH_STATE")" "$before"
check "the publish leaves the spec" "$(md5sum < .ai/specs/blocked.md)" "$before_spec"

# dev-tools/work-queue/tests/test.sh

echo "T120 revise-spec refuses a blocked issue"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: blocked-slice\nstatus: ready\ngate: passed\nissue: 3\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/blocked.md
before=$(md5sum < "$FAKEGH_STATE")
before_spec=$(md5sum < .ai/specs/blocked.md)
out=$("$queue" revise-spec --issue 3 --spec .ai/specs/blocked.md --reason "not good" 2>&1)
check "revise exits 1" "$?" "1"
contains "#3 is blocked by open work: #2" "$out" "the revise refusal names the blocker"
out=$("$queue" revise-spec --issue 3 --spec .ai/specs/blocked.md --reason "not good" --dry-run 2>&1)
check "revise dry run exits 1" "$?" "1"
check "the revise leaves the tracker" "$(md5sum < "$FAKEGH_STATE")" "$before"
check "the revise leaves the spec" "$(md5sum < .ai/specs/blocked.md)" "$before_spec"

# dev-tools/work-queue/tests/test.sh

echo "T121 claim refuses a blocked issue at the spec and plan rungs"
newrepo; seed; "$queue" init >/dev/null
unblock_3
"$queue" move --issue 3 --to agent:spec >/dev/null 2>&1
block_3
out=$(claim_clean "$queue" claim --stage agent:spec --issue 3 2>&1)
check "spec claim exits 1" "$?" "1"
contains "#3 is blocked by open work: #2" "$out" "the spec claim names the blocker"
check "no assignee on the blocked spec claim" "$(field 3 assignees)" ""
"$queue" move --issue 5 --to agent:spec >/dev/null 2>&1
out=$(claim_clean "$queue" claim --stage agent:spec 2>&1)
check "frontier claim exits 0" "$?" "0"
contains "claimed #5" "$out" "the frontier claim skips the blocked issue"
has "chew-test" "$(field 5 assignees)" "the frontier claim assigns issue 5"
check "issue 3 keeps no assignee" "$(field 3 assignees)" ""
jq '(.issues[] | select(.number==3) | .labels) = ["agent:plan","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$(claim_clean "$queue" claim --stage agent:plan --issue 3 2>&1)
check "plan claim exits 1" "$?" "1"
contains "#3 is blocked by open work: #2" "$out" "the plan claim names the blocker"
check "no assignee on the blocked plan claim" "$(field 3 assignees)" ""

echo "T122 the docs state the blocked rung rule"
out=$("$queue" docs 2>&1)
contains "A blocked issue cannot enter the spec or plan rung" "$out" "the reference states the rung gate"
contains "Every edge into \`agent:spec\`, \`human:approve\`, or \`agent:plan\` also refuses an issue with an open blocker" "$out" "the edges section names the gate"
contains "an open linked \`blocked_by\` dependency" "$out" "the reference names linked blockers"

echo "T123 reconcile does not promote a blocked ready spec onto agent:plan"
newrepo; seed; "$queue" init >/dev/null
jq '(.issues[] | select(.number==3) | .labels) = ["agent:spec","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
printf -- '---\ntopic: blocked-slice\nstatus: ready\ngate: passed\nissue: 3\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/blocked.md
out=$("$queue" reconcile 2>&1); check "reconcile exits 0" "$?" "0"
hasnt "agent:plan" "$(labels_of_issue 3)" "a blocked ready spec is not promoted to agent:plan"
has "human:triage" "$(labels_of_issue 3)" "the blocked spec is routed to human:triage"
contains "#3 is blocked by open work: #2" "$out" "the reconcile line names the open blocker"

echo "T124 reconcile does not return a blocked lost-plan item to agent:plan"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: blocked-slice\nstatus: ready\ngate: passed\nissue: 3\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/blocked.md
jq '(.issues[] | select(.number==3) | .labels) = ["agent:build","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$("$queue" reconcile 2>&1); check "reconcile exits 0" "$?" "0"
has "human:triage" "$(labels_of_issue 3)" "the blocked build item is routed to human:triage"
hasnt "agent:plan" "$(labels_of_issue 3)" "a blocked lost-plan item is not moved to agent:plan"
contains "#3 is blocked by open work: #2" "$out" "the reconcile line names the open blocker"

echo "T125 sync-spec comment dry run, refusals, and tracker failures"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: two\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\n---\n\n## Problem Statement\nchanged\n\n## Success Criteria\nx\n' > .ai/specs/two.md
comments_before=$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")
out=$("$queue" sync-spec --spec .ai/specs/two.md --dry-run 2>&1)
check "the comment dry run exits 0" "$?" "0"
contains "would: sync #2" "$out" "the dry run prints the sync"
check "the dry run writes nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$comments_before"
printf -- '---\ntopic: two\nstatus: ready\ngate: passed\nissue: 2\nspec_in: other\n---\n\n## Problem Statement\nchanged\n\n## Success Criteria\nx\n' > .ai/specs/other.md
out=$("$queue" sync-spec --spec .ai/specs/other.md 2>&1)
check "an other spec_in exits 1" "$?" "1"
contains "spec_in:" "$out" "the refusal names spec_in"
check "the refusal posts nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$comments_before"
{ printf -- '---\ntopic: big\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\n---\n\n## Problem Statement\n'; head -c 70000 /dev/zero | tr '\0' 'x'; printf '\n'; } > .ai/specs/big.md
out=$("$queue" sync-spec --spec .ai/specs/big.md 2>&1)
check "the oversize comment sync exits 1" "$?" "1"
contains "65536" "$out" "the refusal names the limit"
check "the oversize sync posts nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$comments_before"
FAKEGH_NO_REPO=1 "$queue" sync-spec --spec .ai/specs/two.md >/dev/null 2>&1
check "no tracker exits 2" "$?" "2"
FAKEGH_DROP_COMMENTS=1 "$queue" sync-spec --spec .ai/specs/two.md >/dev/null 2>&1
check "a dropped comment exits 3" "$?" "3"

build_claim_fixture() {
  newrepo; seed; "$queue" init >/dev/null
  mkdir -p .ai/plans/2026-01-01-x
  printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-x/00-index.md
  (cd .ai/plans/2026-01-01-x && sha256sum 00-index.md > SEAL.sha256)
  printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n' > .ai/specs/two.md
  marker_on 2 '<!-- spec: two-transports -->'
  approval_on 2 .ai/specs/two.md
  jq '.issues[1].labels = ["agent:build","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
}

echo "T126 a build claim prints the saved isolation and execution"
build_claim_fixture
mkdir -p .ai/sdd/2026-01-01-x
printf '# SDD ledger — plan: %s\nIsolation: new branch feat/x in place\nExecution: subagent-driven-development\n' "$(pwd -P)/.ai/plans/2026-01-01-x" > .ai/sdd/2026-01-01-x/progress.md
out=$(claim_clean "$queue" claim --stage agent:build --issue 2 2>&1); code=$?
check "ledger claim exits 0" "$code" "0"
contains "isolation: new branch feat/x in place" "$out" "claim prints the saved isolation phrase"
contains "execution: subagent-driven-development" "$out" "claim prints the saved execution value"
contains "next:     subagent-driven-development" "$out" "claim next follows the saved execution value"

echo "T127 a build claim with no ledger keeps the executing-plans default"
build_claim_fixture
out=$(claim_clean "$queue" claim --stage agent:build --issue 2 2>&1); code=$?
check "no-ledger claim exits 0" "$code" "0"
contains "isolation: none" "$out" "a missing ledger prints isolation none"
contains "execution: none" "$out" "a missing ledger prints execution none"
contains "next:     executing-plans" "$out" "a missing ledger keeps the executing-plans default"

echo "T128 an unknown execution value stops the claim"
build_claim_fixture
mkdir -p .ai/sdd/2026-01-01-x
printf '# SDD ledger — plan: %s\nIsolation: new branch feat/x in place\nExecution: magic-skill\n' "$(pwd -P)/.ai/plans/2026-01-01-x" > .ai/sdd/2026-01-01-x/progress.md
out=$(claim_clean "$queue" claim --stage agent:build --issue 2 2>&1); code=$?
check "unknown execution value exits 1" "$code" "1"
contains "magic-skill" "$out" "the refusal names the value"
contains ".ai/sdd/2026-01-01-x/progress.md" "$out" "the refusal names the ledger path"
hasnt "chew-test" "$(field 2 assignees)" "the refusal claims nobody"
check "the refusal posts no claim comment" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("claim:"))] | length' "$FAKEGH_STATE")" "0"

echo "T129 a build claim stops when two plans name one issue"
build_claim_fixture
mkdir -p .ai/plans/2026-01-02-x
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-02-x/00-index.md
out=$(claim_clean "$queue" claim --stage agent:build --issue 2 2>&1); code=$?
check "two plans exit 1" "$code" "1"
contains ".ai/plans/2026-01-01-x" "$out" "the refusal lists the first plan directory"
contains ".ai/plans/2026-01-02-x" "$out" "the refusal lists the second plan directory"
hasnt "chew-test" "$(field 2 assignees)" "the refusal claims nobody"
check "the refusal posts no claim comment" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("claim:"))] | length' "$FAKEGH_STATE")" "0"

echo "T130 an explicit claim by a second login is refused"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
out=$(claim_clean "$queue" claim --stage agent:spec --issue 2 2>&1); code=$?
check "first claim exits 0" "$code" "0"
contains "claimed #2" "$out" "first claim lands"
out=$(FAKEGH_LOGIN=other-agent "$queue" claim --stage agent:spec --issue 2 2>&1); code=$?
check "second explicit claim exits 1" "$code" "1"
contains "issue #2 is already claimed by chew-test" "$out" "refusal names the issue and holder"
has "chew-test" "$(field 2 assignees)" "holder stays assigned"
hasnt "other-agent" "$(field 2 assignees)" "second login gains no assignee"
check "one claim comment stays" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("claim:"))] | length' "$FAKEGH_STATE")" "1"
out=$(FAKEGH_LOGIN=other-agent "$queue" claim --stage agent:spec --issue 2 --dry-run 2>&1); code=$?
check "dry second claim exits 1" "$code" "1"
contains "issue #2 is already claimed by chew-test" "$out" "dry refusal names the holder"
hasnt "other-agent" "$(field 2 assignees)" "dry refusal assigns nobody"
check "dry refusal posts nothing" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("claim:"))] | length' "$FAKEGH_STATE")" "1"

set_labels() { # $1 issue number, $2 comma-separated labels
  python3 - "$FAKEGH_STATE" "$1" "$2" <<'PY'
import json, sys
p, n, raw = sys.argv[1], int(sys.argv[2]), sys.argv[3]
d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == n:
        i["labels"] = [x for x in raw.split(",") if x]
json.dump(d, open(p, "w"), indent=1)
PY
}

echo "T131 verify accepts labels from the repo list file"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .work-queue
printf '# ghost:only\n\narea:payments\narea:payments\nteam:checkout\n' > .work-queue/labels.txt
set_labels 2 "kind:feature,priority:normal,ghost:label"
set_labels 3 "kind:feature,priority:normal,ghost:only"
set_labels 4 "area:payments"
set_labels 5 "kind:task,priority:normal,envonly:label"
out=$(QUEUE_EXTRA_LABELS=envonly:label "$queue" verify 2>&1)
case "$out" in *"V8 #4"*) bad "a listed label draws no V8" "$out" ;; *) ok "a listed label draws no V8" ;; esac
case "$out" in *"V8 #2"*) ok "an unlisted label still draws V8" ;; *) bad "an unlisted label still draws V8" "$out" ;; esac
case "$out" in *"V8 #5"*) ok "the list file replaces the env setting" ;; *) bad "the list file replaces the env setting" "$out" ;; esac
case "$out" in *"V8 #3"*) ok "a comment line grants no label" ;; *) bad "a comment line grants no label" "$out" ;; esac

echo "T132 verify keeps QUEUE_EXTRA_LABELS when no list file exists"
newrepo; seed; "$queue" init >/dev/null
set_labels 4 "envonly:label"
out=$(QUEUE_EXTRA_LABELS=envonly:label "$queue" verify 2>&1)
case "$out" in *"V8 #4"*) bad "an env label draws no V8 with no list file" "$out" ;; *) ok "an env label draws no V8 with no list file" ;; esac

echo "T133 an empty repo list file replaces the env setting"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .work-queue; : > .work-queue/labels.txt
set_labels 4 "envonly:label"
out=$(QUEUE_EXTRA_LABELS=envonly:label "$queue" verify 2>&1)
case "$out" in *"V8 #4"*) ok "an empty list file still replaces the env setting" ;; *) bad "an empty list file still replaces the env setting" "$out" ;; esac

add_repo_label() { # $1 label name: put it on the fake repo so gh accepts it
  python3 - "$FAKEGH_STATE" "$1" <<'PY'
import json, sys
p, name = sys.argv[1], sys.argv[2]
d = json.load(open(p))
if name not in [l["name"] for l in d["labels"]]:
    d["labels"].append({"name": name, "color": "000000", "description": ""})
json.dump(d, open(p, "w"), indent=1)
PY
}

echo "T134 create accepts a listed extra label and refuses an unlisted one"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .work-queue
printf 'area:payments\n' > .work-queue/labels.txt
add_repo_label area:payments
printf '## What\n\nx\n' > body.md
before=$(jq '.issues | length' "$FAKEGH_STATE")
n=$("$queue" create --title "ticket: listed extra" --body-file body.md --kind kind:feature --park human:triage --label area:payments 2>/dev/null | tail -1 | tr -dc '0-9')
check "the listed number came back" "$n" "20"
has "area:payments" "$(labels_of_issue 20)" "the listed label landed"
has "kind:feature" "$(labels_of_issue 20)" "the kind label landed"
has "human:triage" "$(labels_of_issue 20)" "the park label landed"
out=$("$queue" create --title "ticket: unlisted extra" --body-file body.md --kind kind:feature --park human:triage --label ghost:label 2>&1); code=$?
check "the unlisted create exits 1" "$code" "1"
contains "ghost:label is not on the repo extra label list" "$out" "the refusal names the label"
check "the refusal created nothing" "$(jq '.issues | length' "$FAKEGH_STATE")" "$((before + 1))"
out=$("$queue" create --title "ticket: env extra" --body-file body.md --kind kind:feature --park human:triage --label envonly:label 2>&1); code=$?
check "an env-only label is refused when the file exists" "$code" "1"
out=$(FAKEGH_NO_REPO=1 "$queue" create --title "ticket: unlisted first" --body-file body.md --kind kind:feature --park human:triage --label ghost:label 2>&1); code=$?
check "the refusal precedes the preflight" "$code" "1"
contains "ghost:label is not on the repo extra label list" "$out" "the refusal names the label before preflight"

echo "T135 create refuses extra labels on epics and parked questions"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .work-queue
printf 'area:payments\n' > .work-queue/labels.txt
add_repo_label area:payments
printf '## What\n\nx\n' > body.md
before=$(jq '.issues | length' "$FAKEGH_STATE")
out=$("$queue" create --title "epic: with extra" --body-file body.md --label kind:epic --label area:payments 2>&1); code=$?
check "an epic with an extra exits 1" "$code" "1"
contains "epic" "$out" "the refusal names the epic"
out=$("$queue" create --title "park: question extra" --body-file body.md --park human:question --label area:payments 2>&1); code=$?
check "a parked question with an extra exits 1" "$code" "1"
contains "human:question" "$out" "the refusal names the park"
out=$("$queue" create --title "park: info extra" --body-file body.md --kind kind:bug --park human:info --label area:payments 2>&1); code=$?
check "a parked info item with an extra exits 1" "$code" "1"
contains "human:info" "$out" "the refusal names the park"
out=$("$queue" create --title "park: label info extra" --body-file body.md --kind kind:bug --label human:info --label area:payments 2>&1); code=$?
check "a label-parked info item with an extra exits 1" "$code" "1"
contains "human:info" "$out" "the refusal names the label park"
check "the refusals created nothing" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"
n=$("$queue" create --title "epic: plain" --body-file body.md --label kind:epic 2>/dev/null | tr -dc '0-9')
check "a plain epic exits with a number" "$n" "20"
has "kind:epic" "$(labels_of_issue 20)" "the epic label landed"
hasnt "area:payments" "$(labels_of_issue 20)" "no extra on the epic"

echo "T136 publish-spec takes extra labels from the repo list only"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .work-queue .ai/specs
printf 'area:payments\n' > .work-queue/labels.txt
add_repo_label area:payments
printf -- '---\ntopic: route\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/route.md
before=$(jq '.issues | length' "$FAKEGH_STATE")
out=$("$queue" publish-spec --spec .ai/specs/route.md --new --kind kind:feature --priority priority:normal --label ghost:label 2>&1); code=$?
check "an unlisted new publish exits 1" "$code" "1"
contains "ghost:label is not on the repo extra label list" "$out" "the refusal names the label"
check "the refusal created nothing" "$(jq '.issues | length' "$FAKEGH_STATE")" "$before"
check "the refusal left the spec issue field" "$(grep -c '^issue: 0$' .ai/specs/route.md)" "1"
out=$("$queue" publish-spec --spec .ai/specs/route.md --issue 2 --label ghost:label 2>&1); code=$?
check "an unlisted existing publish exits 1" "$code" "1"
hasnt "agent:plan" "$(labels_of_issue 2)" "the refusal adds no rung label"
hasnt "ghost:label" "$(labels_of_issue 2)" "the refusal adds no extra label"
check "the refusal posts no comment" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "0"
out=$("$queue" publish-spec --spec .ai/specs/route.md --new --kind kind:feature --priority priority:normal --label area:payments 2>&1); code=$?
check "a listed new publish exits 0" "$code" "0"
has "area:payments" "$(labels_of_issue 20)" "the listed label landed on the new issue"
has "human:approve" "$(labels_of_issue 20)" "the rung label landed on the new issue"
printf -- '---\ntopic: route\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/route.md
out=$("$queue" publish-spec --spec .ai/specs/route.md --issue 2 --label area:payments 2>&1); code=$?
check "a listed existing publish exits 0" "$code" "0"
has "area:payments" "$(labels_of_issue 2)" "the listed label landed on the existing issue"
has "human:approve" "$(labels_of_issue 2)" "the rung label landed on the existing issue"

echo "T137 init names each configured label missing from GitHub"
newrepo; seed
mkdir -p .work-queue
printf 'area:payments\nghost:label\nghost:label\nagent:spec\nteam:checkout\n' > .work-queue/labels.txt
add_repo_label area:payments
out=$("$queue" init 2>&1); code=$?
check "init exits 0" "$code" "0"
contains "label 'ghost:label' is missing from the repo" "$out" "a missing label is named"
contains "label 'team:checkout' is missing from the repo" "$out" "a second missing label is named"
case "$out" in *"label 'area:payments' is missing"*) bad "a present label is not named" "$out" ;; *) ok "a present label is not named" ;; esac
case "$out" in *"label 'agent:spec' is missing"*) bad "a vocabulary label is not named" "$out" ;; *) ok "a vocabulary label is not named" ;; esac
check "a duplicate missing label is named once" "$(printf '%s' "$out" | grep -c "label 'ghost:label'")" "1"
check "no missing label was created" "$(jq '[.labels[] | select(.name=="ghost:label" or .name=="team:checkout")] | length' "$FAKEGH_STATE")" "0"
# +1: this block pre-adds the area:payments repo label before init runs.
check "only the vocabulary was created" "$(jq '.labels | length' "$FAKEGH_STATE")" "$((vocab_count + 1))"
rm .work-queue/labels.txt
out=$(QUEUE_EXTRA_LABELS=envghost:label "$queue" init 2>&1); code=$?
check "env-only init exits 0" "$code" "0"
contains "label 'envghost:label' is missing from the repo" "$out" "an env label is named"
printf 'ghost:label\n' > .work-queue/labels.txt
before=$(md5sum < "$FAKEGH_STATE")
out=$("$queue" init --dry-run 2>&1); code=$?
check "dry init exits 0" "$code" "0"
contains "label 'ghost:label' is missing from the repo" "$out" "a dry run names it"
check "a dry run changes nothing" "$(md5sum < "$FAKEGH_STATE")" "$before"

echo "T138 repo list anchors at the git top and QUEUE_LABELS_FILE overrides"
newrepo; seed; "$queue" init >/dev/null
git init -q .
mkdir -p .work-queue
printf 'area:payments\n' > .work-queue/labels.txt
set_labels 4 "area:payments"
mkdir -p sub/dir
out=$(cd sub/dir && "$queue" verify 2>&1)
case "$out" in *"V8 #4"*) bad "the root list applies from a subdirectory" "$out" ;; *) ok "the root list applies from a subdirectory" ;; esac
printf 'custom:listed\n' > custom-labels.txt
set_labels 4 "custom:listed"
out=$(QUEUE_LABELS_FILE=custom-labels.txt "$queue" verify 2>&1)
case "$out" in *"V8 #4"*) bad "QUEUE_LABELS_FILE overrides the path" "$out" ;; *) ok "QUEUE_LABELS_FILE overrides the path" ;; esac
rm .work-queue/labels.txt; mkdir .work-queue/labels.txt
out=$("$queue" verify 2>&1); code=$?
check "an unreadable list exits 2" "$code" "2"
contains "could not read the repo label list" "$out" "the failure names the list"

echo "T139 chronicle posts a marked entry under a held claim"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
labels_before=$(labels_of_issue 2)
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean --detail base=abc123 2>&1)
check "chronicle exits 0" "$?" "0"
contains "chronicled #2" "$out" "the post is printed"
entry=$(last_comment 2)
check "the marker is the first line" "$(printf '%s' "$entry" | head -1)" "<!-- chronology: step=revalidate issue=2 -->"
contains "class: clean" "$entry" "the entry carries the class"
contains "base: abc123" "$entry" "the entry carries the base"
contains "claim: chew-test" "$entry" "the entry carries the claim login"
contains "- work: spec" "$entry" "the entry carries the claim rung"
contains "- started:" "$entry" "the entry carries the claim start"
check "labels are unchanged" "$(labels_of_issue 2)" "$labels_before"
comments_after=$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean --detail base=abc123 2>&1)
check "a repeat chronicle exits 0" "$?" "0"
contains "already chronicled #2" "$out" "the repeat is a no-op"
check "the repeat posts nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$comments_after"
out=$(claim_clean "$queue" chronicle --issue 2 --step plan-sealed --detail plan=.ai/plans/x/00-index.md --detail seal=verified --dry-run 2>&1)
check "the dry run exits 0" "$?" "0"
contains "would: chronicle #2" "$out" "the dry run prints the post"
check "the dry run writes nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$comments_after"

echo "T140 chronicle refuses posts without a held claim"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
comments_before=$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")
jq --argjson n 2 --argjson cid 90 --arg body "claim: other-agent" '
  (.issues[] | select(.number==$n)).comments += [{"id": $cid, "body": $body, "author": "other-agent"}]
  | .next_comment = 90
' "$FAKEGH_STATE" > "$FAKEGH_STATE.tmp" && mv "$FAKEGH_STATE.tmp" "$FAKEGH_STATE"
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean --detail base=abc123 2>&1)
check "a foreign newest claim exits 1" "$?" "1"
contains "claim: other-agent" "$out" "the refusal names the newest claim"
check "the refusal posts nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$((comments_before + 1))"

echo "T140b chronicle refuses bad steps, details, and oversize entries"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
comments_before=$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")
out=$(claim_clean "$queue" chronicle --issue 2 --step bogus --detail class=clean 2>&1)
check "an unknown step exits 1" "$?" "1"
contains "unknown step" "$out" "the refusal names the step rule"
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean 2>&1)
check "a missing base exits 1" "$?" "1"
contains "base" "$out" "the refusal names the missing detail"
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=bogus --detail base=abc123 2>&1)
check "a bad class exits 1" "$?" "1"
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=mechanical --detail base=abc123 2>&1)
check "a mechanical entry without sync exits 1" "$?" "1"
out=$(claim_clean "$queue" chronicle --issue 2 --step plan-sealed --detail plan=.ai/plans/x/00-index.md --detail seal=unverified 2>&1)
check "a bad seal value exits 1" "$?" "1"
big=$(head -c 70000 /dev/zero | tr '\0' 'x')
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean --detail "base=$big" 2>&1)
check "an oversize entry exits 1" "$?" "1"
contains "65536" "$out" "the refusal names the limit"
check "no refusal posts a comment" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$comments_before"
out=$(claim_clean "$queue" chronicle --issue 5 --step revalidate --detail class=clean --detail base=abc123 2>&1)
check "an issue with no queue label exits 1" "$?" "1"

echo "T140c chronicle tracker failures exit 2 and 3"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
FAKEGH_NO_REPO=1 claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean --detail base=abc123 >/dev/null 2>&1
check "no tracker exits 2" "$?" "2"
FAKEGH_DROP_COMMENTS=1 claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean --detail base=abc123 >/dev/null 2>&1
check "a dropped comment exits 3" "$?" "3"

echo "T141 the docs state the chronicle contract"
doc=$(cd "$here/.." && "$queue" docs)
contains '<!-- chronology:' "$doc" "the pipeline doc names the marker"
contains "chronicle" "$doc" "the pipeline doc names the verb"
contains "held claim" "$doc" "the pipeline doc names the claim rule"
readme=$(cat "$here/../README.md")
contains "work-queue chronicle --issue N --step" "$readme" "the README lists the command"
contains "chronology" "$readme" "the README states the entry name"

echo "T142 chronicle refusal coverage and successful variants"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
jq --argjson n 2 '(.issues[] | select(.number==$n)).assignees = ["chew-test"]' "$FAKEGH_STATE" > "$FAKEGH_STATE.tmp" && mv "$FAKEGH_STATE.tmp" "$FAKEGH_STATE"
labels_before=$(labels_of_issue 2); assignees_before=$(field 2 assignees); comments_before=$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean --detail base=abc123 2>&1)
check "queue-labeled unclaimed exits 1" "$?" "1"
contains "no claim comment by chew-test" "$out" "the unclaimed refusal names the missing claim"
check "the unclaimed refusal keeps labels" "$(labels_of_issue 2)" "$labels_before"
check "the unclaimed refusal keeps assignees" "$(field 2 assignees)" "$assignees_before"
check "the unclaimed refusal posts nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$comments_before"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
jq --argjson n 2 --argjson cid 90 --arg body "claim: other-agent" '
  (.issues[] | select(.number==$n)).assignees = ["chew-test"]
  | (.issues[] | select(.number==$n)).comments += [{"id": $cid, "body": $body, "author": "other-agent"}]
  | .next_comment = 90
' "$FAKEGH_STATE" > "$FAKEGH_STATE.tmp" && mv "$FAKEGH_STATE.tmp" "$FAKEGH_STATE"
labels_before=$(labels_of_issue 2); assignees_before=$(field 2 assignees); comments_before=$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean --detail base=abc123 2>&1)
check "no-own-claim with a foreign claim exits 1" "$?" "1"
contains "claim: other-agent" "$out" "the no-own-claim refusal names the newest claim"
check "the no-own-claim refusal keeps labels" "$(labels_of_issue 2)" "$labels_before"
check "the no-own-claim refusal keeps assignees" "$(field 2 assignees)" "$assignees_before"
check "the no-own-claim refusal posts nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$comments_before"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
jq --argjson n 2 '(.issues[] | select(.number==$n)).labels |= map(if . == "agent:spec" then "agent:plan" else . end)' "$FAKEGH_STATE" > "$FAKEGH_STATE.tmp" && mv "$FAKEGH_STATE.tmp" "$FAKEGH_STATE"
labels_before=$(labels_of_issue 2); assignees_before=$(field 2 assignees); comments_before=$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean --detail base=abc123 2>&1)
check "claimed-other-rung exits 1" "$?" "1"
contains "claim: chew-test" "$out" "the wrong-rung refusal names the newest claim"
contains "agent:plan" "$out" "the wrong-rung refusal names the current rung"
check "the wrong-rung refusal keeps labels" "$(labels_of_issue 2)" "$labels_before"
check "the wrong-rung refusal keeps assignees" "$(field 2 assignees)" "$assignees_before"
check "the wrong-rung refusal posts nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$comments_before"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
labels_before=$(labels_of_issue 2); assignees_before=$(field 2 assignees); comments_before=$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")
export FAKEGH_LOGIN=other-agent
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean --detail base=abc123 2>&1); code=$?
export FAKEGH_LOGIN=chew-test
check "non-assignee caller exits 1" "$code" "1"
contains "is not an assignee" "$out" "the non-assignee refusal names the caller"
contains "claim: chew-test" "$out" "the non-assignee refusal names the newest claim"
check "the non-assignee refusal keeps labels" "$(labels_of_issue 2)" "$labels_before"
check "the non-assignee refusal keeps assignees" "$(field 2 assignees)" "$assignees_before"
check "the non-assignee refusal posts nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$comments_before"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
jq --argjson n 2 '(.issues[] | select(.number==$n)).labels |= map(select(. != "agent:spec"))' "$FAKEGH_STATE" > "$FAKEGH_STATE.tmp" && mv "$FAKEGH_STATE.tmp" "$FAKEGH_STATE"
labels_before=$(labels_of_issue 2); assignees_before=$(field 2 assignees); comments_before=$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean --detail base=abc123 2>&1)
check "no-queue-label with a claim exits 1" "$?" "1"
contains "no queue label" "$out" "the no-label refusal names the missing label"
contains "claim: chew-test" "$out" "the no-label refusal names the newest claim"
check "the no-label refusal keeps labels" "$(labels_of_issue 2)" "$labels_before"
check "the no-label refusal keeps assignees" "$(field 2 assignees)" "$assignees_before"
check "the no-label refusal posts nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$comments_before"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
labels_before=$(labels_of_issue 2); assignees_before=$(field 2 assignees); comments_before=$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean --detail base=abc123 --detail bogus=x 2>&1)
check "an unknown detail key exits 1" "$?" "1"
contains "bogus" "$out" "the unknown-detail refusal names the key"
check "the unknown-detail refusal keeps labels" "$(labels_of_issue 2)" "$labels_before"
check "the unknown-detail refusal keeps assignees" "$(field 2 assignees)" "$assignees_before"
check "the unknown-detail refusal posts nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$comments_before"
out=$(claim_clean "$queue" chronicle --issue 2 --step bogus --detail class=clean 2>&1)
check "a bad step under a held claim exits 1" "$?" "1"
big=$(head -c 70000 /dev/zero | tr '\0' 'x')
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=clean --detail "base=$big" 2>&1)
check "an oversize entry under a held claim exits 1" "$?" "1"
check "the bad-input refusals keep labels" "$(labels_of_issue 2)" "$labels_before"
check "the bad-input refusals keep assignees" "$(field 2 assignees)" "$assignees_before"
check "the bad-input refusals post nothing" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "$comments_before"
out=$(claim_clean "$queue" chronicle --issue 2 --step revalidate --detail class=mechanical --detail base=abc123 --detail new-base=def456 --detail sync=comment 2>&1)
check "a mechanical chronicle exits 0" "$?" "0"
contains "chronicled #2" "$out" "the mechanical post is printed"
entry=$(last_comment 2)
check "the mechanical marker is the first line" "$(printf '%s' "$entry" | head -1)" "<!-- chronology: step=revalidate issue=2 -->"
contains "class: mechanical" "$entry" "the mechanical entry carries the class"
contains "new-base: def456" "$entry" "the mechanical entry carries the new base"
contains "sync: comment" "$entry" "the mechanical entry carries the sync"
contains "claim: chew-test" "$entry" "the mechanical entry carries the claim login"
check "the mechanical post keeps labels" "$(labels_of_issue 2)" "$labels_before"
out=$(claim_clean "$queue" chronicle --issue 2 --step plan-sealed --detail plan=.ai/plans/x/00-index.md --detail seal=verified 2>&1)
check "a plan-sealed chronicle exits 0" "$?" "0"
contains "chronicled #2" "$out" "the plan-sealed post is printed"
entry=$(last_comment 2)
check "the plan-sealed marker is the first line" "$(printf '%s' "$entry" | head -1)" "<!-- chronology: step=plan-sealed issue=2 -->"
contains "plan: .ai/plans/x/00-index.md" "$entry" "the plan-sealed entry carries the plan"
contains "seal: verified" "$entry" "the plan-sealed entry carries the seal"
contains "claim: chew-test" "$entry" "the plan-sealed entry carries the claim login"
check "the plan-sealed post keeps labels" "$(labels_of_issue 2)" "$labels_before"
check "the plan-sealed post keeps assignees" "$(field 2 assignees)" "$assignees_before"
out=$(claim_clean "$queue" chronicle --issue 2 --step plan-sealed --detail plan="$PWD/.ai/plans/y/00-index.md" --detail seal=verified 2>&1)
check "an absolute plan path chronicle exits 0" "$?" "0"
entry=$(last_comment 2)
contains "plan: .ai/plans/y/00-index.md" "$entry" "an absolute plan path is stored relative"

echo "T143 build claim and move refuse without a published spec"
newrepo; seed; "$queue" init >/dev/null
mkdir -p .ai/plans/2026-01-01-b
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-b/00-index.md
(cd .ai/plans/2026-01-01-b && sha256sum 00-index.md > SEAL.sha256)
out=$("$queue" move --issue 2 --to agent:build --plan .ai/plans/2026-01-01-b/00-index.md 2>&1); check "move without marker exits 1" "$?" "1"
contains "publish-spec" "$out" "the move refusal names publish-spec"
hasnt "agent:build" "$(labels_of_issue 2)" "the rung stays off build"
jq '(.issues[] | select(.number==2)).labels = ["agent:build","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/s.edit" && cp "$tmp/s.edit" "$FAKEGH_STATE"
out=$(claim_clean "$queue" claim --stage agent:build --issue 2 --dry-run 2>&1); check "dry claim without marker exits 1" "$?" "1"
contains "publish-spec" "$out" "the dry refusal names publish-spec"
out=$(claim_clean "$queue" claim --stage agent:build --issue 2 2>&1); check "claim without marker exits 1" "$?" "1"
contains "publish-spec" "$out" "the claim refusal names publish-spec"
check "no assignee landed" "$(field 2 assignees)" ""
marker_on 2 '<!-- spec: two-transports -->

## Problem Statement
x'
printf -- '---\ntopic: two-transports\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n' > .ai/specs/two.md
approval_on 2 .ai/specs/two.md
out=$(claim_clean "$queue" claim --stage agent:build --issue 2 2>&1); check "claim with marker and seal exits 0" "$?" "0"
printf '# changed\n' >> .ai/plans/2026-01-01-b/00-index.md
out=$(claim_clean "$queue" claim --stage agent:build --issue 2 2>&1); check "claim with a broken seal exits 1" "$?" "1"
contains "seal does not verify" "$out" "the refusal names the seal"
marker_on 5 '<!-- spec: built -->

## Problem Statement
x'
jq '(.issues[] | select(.number==5)).labels = ["agent:build","kind:task","priority:normal"]' "$FAKEGH_STATE" > "$tmp/s.edit" && cp "$tmp/s.edit" "$FAKEGH_STATE"
out=$(claim_clean "$queue" claim --stage agent:build --issue 5 2>&1); check "claim with no plan exits 1" "$?" "1"
contains "no sealed plan" "$out" "the refusal names the missing plan"

echo "T144 publish-spec repeats are no-ops"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: repeat\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/repeat.md
out=$("$queue" publish-spec --spec .ai/specs/repeat.md --new --kind kind:feature --priority priority:normal 2>&1); check "first publish exits 0" "$?" "0"
out=$("$queue" publish-spec --spec .ai/specs/repeat.md --new --kind kind:feature --priority priority:normal 2>&1); check "same-file repeat exits 0" "$?" "0"
check "one issue came from two publishes" "$(jq '.issues | length' "$FAKEGH_STATE")" "7"
contains "route: human:approve" "$out" "the repeat still routes to plan"
printf -- '---\ntopic: repeat\nstatus: ready\ngate: passed\nissue: 20\nspec_in: body\n---\n\n## Problem Statement\ndifferent words\n\n## Success Criteria\nx\n' > .ai/specs/repeat.md
out=$("$queue" publish-spec --spec .ai/specs/repeat.md --new --kind kind:feature --priority priority:normal 2>&1); check "a changed body still refuses exits 1" "$?" "1"
contains "already names issue 20" "$out" "the refusal names the owning issue"
printf -- '---\ntopic: twox\nstatus: ready\ngate: passed\nissue: 2\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/twox.md
out=$("$queue" publish-spec --spec .ai/specs/twox.md --issue 2 2>&1); check "issue publish exits 0" "$?" "0"
"$queue" approve-spec --issue 2 --spec .ai/specs/twox.md >/dev/null 2>&1
mkdir -p .ai/plans/2026-01-01-b
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-b/00-index.md
(cd .ai/plans/2026-01-01-b && sha256sum 00-index.md > SEAL.sha256)
"$queue" move --issue 2 --to agent:build --plan .ai/plans/2026-01-01-b/00-index.md >/dev/null 2>&1; check "move to build exits 0" "$?" "0"
out=$("$queue" publish-spec --spec .ai/specs/twox.md --issue 2 2>&1); check "repeat at build exits 0" "$?" "0"
has "agent:build" "$(labels_of_issue 2)" "the rung stays at build"
hasnt "agent:plan" "$(labels_of_issue 2)" "the rung does not regress to plan"
contains "route: agent:build" "$out" "the report names the kept rung"
check "one spec comment stands" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- spec:"))] | length' "$FAKEGH_STATE")" "1"
printf -- '---\ntopic: repeat\nstatus: ready\ngate: passed\nissue: 20\nspec_in: body\n---\n\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/repeat.md
jq '(.issues[] | select(.number==20)).body |= "\n\n" + .' "$FAKEGH_STATE" > "$tmp/s.edit" && cp "$tmp/s.edit" "$FAKEGH_STATE"
out=$("$queue" publish-spec --spec .ai/specs/repeat.md --new --kind kind:feature --priority priority:normal 2>&1); check "leading-blank repeat exits 0" "$?" "0"
printf -- '---\ntopic: guard\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nguard\n\n## Success Criteria\nx\n' > .ai/specs/guard.md
out=$("$queue" publish-spec --spec .ai/specs/guard.md --new --kind kind:feature --priority priority:normal 2>&1); check "guard first publish exits 0" "$?" "0"
guard_num=$(sed -n 's/^issue: *//p' .ai/specs/guard.md | head -1)
jq --argjson n "$guard_num" '(.issues[] | select(.number==$n)).labels = ["agent:build","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/s.edit" && cp "$tmp/s.edit" "$FAKEGH_STATE"
printf -- '---\ntopic: guard\nstatus: ready\ngate: passed\nissue: 0\n---\n\n## Problem Statement\nguard\n\n## Success Criteria\nx\n' > .ai/specs/guard.md
out=$(FAKEGH_FAIL_READS=labels "$queue" publish-spec --spec .ai/specs/guard.md --new --kind kind:feature --priority priority:normal 2>&1); check "adopt label read failure exits 2" "$?" "2"
has "agent:build" "$(labels_of_issue "$guard_num")" "the rung stays at build after the failed read"
hasnt "agent:plan" "$(labels_of_issue "$guard_num")" "the rung does not gain plan after the failed read"

echo "T145 dependencies come from structured edges only"
newrepo; seed; "$queue" init >/dev/null
jq '(.issues[] | select(.number==4)).body = "## Outcome\nx\n\n## Boundary\ny\n\n## Depends on\n- #2\n" | (.issues[] | select(.number==2)).labels += ["agent:spec"] | (.issues[] | select(.number==3)).labels += ["agent:spec"] | (.issues[] | select(.number==4)).labels += ["agent:spec","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/s.edit" && cp "$tmp/s.edit" "$FAKEGH_STATE"
out=$("$queue" list --stage agent:spec 2>&1)
case "$out" in *"blocked slice"*) bad "structured-blocked issue stays listed" "$out" ;; *) ok "structured-blocked issue leaves the list" ;; esac
case "$out" in *"missing label"*) ok "prose-only issue stays listed" ;; *) bad "prose-only issue left the list" "$out" ;; esac
out=$("$queue" move --issue 3 --to agent:spec 2>&1); check "blocked move exits 1" "$?" "1"
contains "blocked by open work: #2" "$out" "the refusal names the edge blocker"
out=$(claim_clean "$queue" claim --stage agent:spec --issue 4 2>&1); check "prose-only claim exits 0" "$?" "0"
jq '(.issues[] | select(.number==2)).state = "CLOSED"' "$FAKEGH_STATE" > "$tmp/s.edit" && cp "$tmp/s.edit" "$FAKEGH_STATE"
out=$("$queue" list --stage agent:spec --json 2>&1)
case "$out" in *'"number":3'*'"blocked_by":[2]'*) ok "closed blocker frees the issue and edge shows" ;; *) bad "closed blocker case" "$out" ;; esac
out=$(FAKEGH_FAIL_READS=dependencies "$queue" list --stage agent:spec 2>&1); check "unreadable edges exit 2" "$?" "2"

echo "T146 verify-spec-sync hashes local and published spec text"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: slice-test\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\n---\n## Problem Statement\nx\n' > .ai/specs/slice.md
marker_on 2 $'<!-- spec: slice-test -->\n\n## Problem Statement\nx\n'
out=$("$queue" verify-spec-sync --spec .ai/specs/slice.md 2>&1); check "a clean comment spec exits 0" "$?" "0"
contains "spec in sync #2" "$out" "the verdict names the issue"
clean_hash=$(printf '%s' "$out" | grep -oE '[0-9a-f]{64}' | head -1)
check "the verdict prints one hash" "${#clean_hash}" "64"
expected_hash=$(python3 -c "import hashlib; print(hashlib.sha256(b'<!-- spec: slice-test -->\n\n## Problem Statement\nx\n').hexdigest())")
contains "$expected_hash" "$out" "the verdict prints the exact normalized hash"
printf -- '---\ntopic: slice-test\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\n---\n## Problem Statement\nchanged\n' > .ai/specs/slice.md
out=$("$queue" verify-spec-sync --spec .ai/specs/slice.md 2>&1); check "a drifted spec exits 1" "$?" "1"
contains "drift" "$out" "the refusal names the drift"
contains "sync-spec" "$out" "the refusal names the fix"
drift_hash=$(printf '%s' "$out" | grep -oE '[0-9a-f]{64}' | tail -1)
[ -n "$drift_hash" ] && [ "$drift_hash" != "$clean_hash" ] && ok "the drift hashes differ" || bad "the drift hashes differ" "$out"
check "drift posts no comment" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- spec:"))] | length' "$FAKEGH_STATE")" "1"
printf -- '---\ntopic: built\nstatus: ready\ngate: passed\nissue: 5\nspec_in: comment\n---\n## Problem Statement\nz\n' > .ai/specs/five.md
out=$("$queue" verify-spec-sync --spec .ai/specs/five.md 2>&1); check "an unpublished spec exits 1" "$?" "1"
contains "no published spec text" "$out" "the refusal names the missing text"
contains "publish-spec" "$out" "the refusal names publish-spec"
jq '(.issues[] | select(.number==3)).body = "<!-- spec: three -->\n\n## Problem Statement\ny\n"' "$FAKEGH_STATE" > "$tmp/s.edit" && cp "$tmp/s.edit" "$FAKEGH_STATE"
printf -- '---\ntopic: three\nstatus: ready\ngate: passed\nissue: 3\nspec_in: body\n---\n## Problem Statement\ny\n' > .ai/specs/three.md
out=$("$queue" verify-spec-sync --spec .ai/specs/three.md 2>&1); check "a clean body spec exits 0" "$?" "0"
contains "spec in sync #3" "$out" "the body verdict names the issue"
printf -- '---\ntopic: three\nstatus: ready\ngate: passed\nissue: 3\nspec_in: body\n---\n## Problem Statement\nchanged\n' > .ai/specs/three.md
out=$("$queue" verify-spec-sync --spec .ai/specs/three.md 2>&1); check "a drifted body spec exits 1" "$?" "1"
printf -- '---\ntopic: noissue\nstatus: ready\ngate: passed\nissue: 0\nspec_in: comment\n---\n## Problem Statement\nx\n' > .ai/specs/noissue.md
out=$("$queue" verify-spec-sync --spec .ai/specs/noissue.md 2>&1); check "a spec with no issue exits 1" "$?" "1"
contains "names no issue" "$out" "the refusal names the missing issue"
printf -- '---\ntopic: other\nstatus: ready\ngate: passed\nissue: 2\n---\n## Problem Statement\nx\n' > .ai/specs/other.md
out=$("$queue" verify-spec-sync --spec .ai/specs/other.md 2>&1); check "a spec with no spec_in exits 1" "$?" "1"
contains "spec_in:" "$out" "the refusal names spec_in"
printf -- '---\ntopic: slice-test\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\n---\n## Problem Statement\nx\n' > .ai/specs/slice.md
out=$("$queue" verify-spec-sync --spec .ai/specs/slice.md --dry-run 2>&1); check "a dry run on a clean spec exits 0" "$?" "0"
contains "spec in sync #2" "$out" "the dry run prints the same verdict"
FAKEGH_NO_REPO=1 "$queue" verify-spec-sync --spec .ai/specs/slice.md >/dev/null 2>&1; check "no tracker exits 2" "$?" "2"

echo "T147 verify-slice aggregates the five acceptance predicates"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: slice-test\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\n---\n## Problem Statement\nx\n- Work-queue bump kind: minor.\n' > .ai/specs/slice.md
marker_on 2 $'<!-- spec: slice-test -->\n\n## Problem Statement\nx\n- Work-queue bump kind: minor.\n'
mkdir -p .ai/plans/2026-01-01-slice
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-slice/00-index.md
(cd .ai/plans/2026-01-01-slice && sha256sum 00-index.md > SEAL.sha256)
printf 'base\n' > track.txt
git init -q -b main >/dev/null 2>&1
git config user.email test@example.com; git config user.name test
git add -A >/dev/null 2>&1; git commit -q -m base
git checkout -q -b feat/slice-test
printf 'work\n' >> track.txt
git add -A >/dev/null 2>&1; git commit -q -m work
slice_args="--issue 2 --spec .ai/specs/slice.md --plan .ai/plans/2026-01-01-slice/00-index.md --branch feat/slice-test"
out=$("$queue" verify-slice $slice_args 2>&1); check "a complete slice exits 0" "$?" "0"
contains "pass marker:" "$out" "the marker passes"
contains "pass seal:" "$out" "the seal passes"
contains "pass bump: minor" "$out" "the bump field passes"
contains "pass sync-clean:" "$out" "sync is clean"
contains "pass slice-commits:" "$out" "slice commits pass"
contains "5/5 predicates passed" "$out" "the summary counts five"
before_state=$(sha256sum "$FAKEGH_STATE" | cut -d' ' -f1)
"$queue" verify-slice $slice_args >/dev/null 2>&1
check "verify-slice writes no tracker state" "$(sha256sum "$FAKEGH_STATE" | cut -d' ' -f1)" "$before_state"
out=$("$queue" verify-slice --issue 2 --spec .ai/specs/slice.md 2>&1); check "a missing flag exits 1" "$?" "1"
contains "usage: work-queue verify-slice" "$out" "the refusal prints the usage"
printf '# changed\n' >> .ai/plans/2026-01-01-slice/00-index.md
out=$("$queue" verify-slice $slice_args 2>&1); check "a broken seal exits 1" "$?" "1"
contains "fail seal:" "$out" "the seal fails"
contains "pass marker:" "$out" "the marker still passes"
check "all five lines print" "$(printf '%s\n' "$out" | grep -cE '^(pass|fail) ')" "5"
(cd .ai/plans/2026-01-01-slice && sha256sum 00-index.md > SEAL.sha256)
jq '(.issues[] | select(.number==2)).comments = []' "$FAKEGH_STATE" > "$tmp/s.edit" && cp "$tmp/s.edit" "$FAKEGH_STATE"
out=$("$queue" verify-slice $slice_args 2>&1); check "a missing marker exits 1" "$?" "1"
contains "fail marker:" "$out" "the marker fails"
contains "fail sync-clean:" "$out" "sync fails with no text"
marker_on 2 $'<!-- spec: slice-test -->\n\n## Problem Statement\nx\n- Work-queue bump kind: minor.\n'
printf -- '---\ntopic: slice-test\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\n---\n## Problem Statement\nx\n' > .ai/specs/slice.md
out=$("$queue" verify-slice $slice_args 2>&1); check "a missing bump kind exits 1" "$?" "1"
contains "fail bump:" "$out" "the bump field fails"
printf -- '---\ntopic: slice-test\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\n---\n## Problem Statement\nx\n- Work-queue bump kind: yearly.\n' > .ai/specs/slice.md
out=$("$queue" verify-slice $slice_args 2>&1); check "a non-kind word in place of a kind exits 1" "$?" "1"
contains "fail bump:" "$out" "only patch, minor, or major pass"
printf -- '---\ntopic: slice-test\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\n---\n## Problem Statement\nx\n- Work-queue bump kind: minor.\n' > .ai/specs/slice.md
printf -- '---\nissue: 5\n---\n\n# plan\n' > .ai/plans/2026-01-01-slice/00-index.md
(cd .ai/plans/2026-01-01-slice && sha256sum 00-index.md > SEAL.sha256)
out=$("$queue" verify-slice $slice_args 2>&1); check "a plan for another issue exits 1" "$?" "1"
contains "fail seal:" "$out" "the seal fails on ownership"
contains "owned by issue 5" "$out" "the refusal names the owner"
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-slice/00-index.md
(cd .ai/plans/2026-01-01-slice && sha256sum 00-index.md > SEAL.sha256)
out=$("$queue" verify-slice --issue 2 --spec .ai/specs/slice.md --plan .ai/plans/2026-01-01-slice/00-index.md --branch main 2>&1); check "zero slice commits exits 1" "$?" "1"
contains "fail slice-commits:" "$out" "zero commits fail"
contains "0 commits on main over main" "$out" "the refusal counts the commits"
out=$("$queue" verify-slice --issue 2 --spec .ai/specs/slice.md --plan .ai/plans/2026-01-01-slice/00-index.md --branch feat/nope 2>&1); check "an unknown branch exits 1" "$?" "1"
contains "does not resolve" "$out" "the refusal names the branch"
out=$("$queue" verify-slice $slice_args --base nope 2>&1); check "an unknown base exits 1" "$?" "1"
contains "base 'nope' does not resolve" "$out" "the refusal names the base"
out=$("$queue" verify-slice $slice_args 2>&1); check "the restored slice exits 0" "$?" "0"
contains "5/5 predicates passed" "$out" "the restored slice passes"

echo "T148 the docs state both verify commands"
out=$("$queue" docs 2>&1)
contains "verify-spec-sync --spec" "$out" "the pipeline docs name the sync check"
contains "verify-slice --issue" "$out" "the pipeline docs name the slice check"
contains "read-only" "$out" "the pipeline docs state the read-only rule"
contains "slice-commits" "$out" "the pipeline docs name the predicates"
contains "verify-spec-sync --spec" "$(cat "$here/../README.md")" "the tool README names the sync check"
contains "verify-slice --issue" "$(cat "$here/../README.md")" "the tool README names the slice check"

echo "T149 verify-slice refuses a non-index plan file in a sealed dir"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: slice-test\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\n---\n## Problem Statement\nx\n- Work-queue bump kind: minor.\n' > .ai/specs/slice.md
marker_on 2 $'<!-- spec: slice-test -->\n\n## Problem Statement\nx\n- Work-queue bump kind: minor.\n'
mkdir -p .ai/plans/2026-01-01-slice
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-slice/00-index.md
printf -- '---\nissue: 2\n---\n\n# notes\n' > .ai/plans/2026-01-01-slice/notes.md
(cd .ai/plans/2026-01-01-slice && sha256sum 00-index.md > SEAL.sha256)
printf 'base\n' > track.txt
git init -q -b main >/dev/null 2>&1
git config user.email test@example.com; git config user.name test
git add -A >/dev/null 2>&1; git commit -q -m base
git checkout -q -b feat/slice-test
printf 'work\n' >> track.txt
git add -A >/dev/null 2>&1; git commit -q -m work
out=$("$queue" verify-slice --issue 2 --spec .ai/specs/slice.md --plan .ai/plans/2026-01-01-slice/notes.md --branch feat/slice-test 2>&1); check "a non-index plan file in the sealed dir exits 1" "$?" "1"
contains "fail seal:" "$out" "the seal fails on the wrong plan file"
contains "--plan must be" "$out" "the refusal names the plan form"
contains "00-index.md" "$out" "the refusal names the index file"
check "all five lines print on a suffix failure" "$(printf '%s\n' "$out" | grep -cE '^(pass|fail) ')" "5"
out=$("$queue" verify-slice --issue 2 --spec .ai/specs/slice.md --plan .ai/plans/2026-01-01-slice/00-index.md --branch feat/slice-test 2>&1); check "the correct plan path passes the seal again" "$?" "0"
contains "pass seal:" "$out" "the seal passes on the index file"
contains "5/5 predicates passed" "$out" "the restored slice passes"

echo "T150 verify-slice fails a bump kind on the next line"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: slice-test\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\n---\n## Problem Statement\nx\n- Work-queue bump kind:\nminor.\n' > .ai/specs/slice.md
marker_on 2 $'<!-- spec: slice-test -->\n\n## Problem Statement\nx\n- Work-queue bump kind:\nminor.\n'
mkdir -p .ai/plans/2026-01-01-slice
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-slice/00-index.md
(cd .ai/plans/2026-01-01-slice && sha256sum 00-index.md > SEAL.sha256)
printf 'base\n' > track.txt
git init -q -b main >/dev/null 2>&1
git config user.email test@example.com; git config user.name test
git add -A >/dev/null 2>&1; git commit -q -m base
git checkout -q -b feat/slice-test
printf 'work\n' >> track.txt
git add -A >/dev/null 2>&1; git commit -q -m work
out=$("$queue" verify-slice --issue 2 --spec .ai/specs/slice.md --plan .ai/plans/2026-01-01-slice/00-index.md --branch feat/slice-test 2>&1); check "a bump kind on the next line exits 1" "$?" "1"
contains "fail bump:" "$out" "the bump field fails on a split line"
check "all five lines print on a bump failure" "$(printf '%s\n' "$out" | grep -cE '^(pass|fail) ')" "5"
contains "4/5 predicates passed" "$out" "only the bump predicate fails"

echo "T151 kind:epic is the container kind, and kind:intent is the old kind"
newrepo; seed
printf '# Epic\n\n## Slices\n' > /tmp/epic-parent.md
out=$("$queue" create --title "epic: parent" --body-file /tmp/epic-parent.md --label kind:epic 2>&1); rc=$?
check "a parent create with kind:epic exits 0" "$rc" "0"
n=$(printf '%s' "$out" | tr -dc '0-9')
check "the created parent carries kind:epic and no queue label" "$(labels_of_issue "$n")" "kind:epic"
check "create made the kind:epic label when the repo lacked it" "$(jq -r '[.labels[] | select(.name=="kind:epic")] | length' "$FAKEGH_STATE")" "1"
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
clean = {1: ["kind:epic"], 2: ["kind:feature", "priority:normal", "agent:spec"],
         3: ["kind:feature", "priority:normal", "human:triage"], 4: ["human:info"],
         5: ["kind:task", "priority:normal", "human:triage"]}
for i in d["issues"]:
    if i["number"] in clean: i["labels"] = clean[i["number"]]
json.dump(d, open(p, "w"), indent=1)
PY
out=$("$queue" list --stage agent:spec 2>&1)
contains "2" "$out" "the listing holds queued work"
case "$out" in *"$n"$'\t'*) bad "the listing omits the parent" "$out" ;; *) ok "the listing omits the parent" ;; esac
out=$("$queue" verify 2>&1); check "verify is clean for a kind:epic parent" "$?" "0"
contains "clean: no drift" "$out" "no finding names the parent"
python3 - "$FAKEGH_STATE" "$n" <<'PY'
import json, sys
p, n = sys.argv[1], int(sys.argv[2]); d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == n: i["labels"] = ["kind:intent"]
json.dump(d, open(p, "w"), indent=1)
PY
out=$("$queue" verify 2>&1); check "verify reports an unretagged parent" "$?" "3"
contains "V18 #$n" "$out" "the finding names the issue"
line=$(printf '%s\n' "$out" | grep "V18 #$n" || true)
contains "kind:intent" "$line" "the finding names the old kind"
python3 - "$FAKEGH_STATE" "$n" <<'PY'
import json, sys
p, n = sys.argv[1], int(sys.argv[2]); d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == n: i["labels"] = ["kind:intent", "agent:spec"]
json.dump(d, open(p, "w"), indent=1)
PY
out=$("$queue" verify 2>&1)
contains "V12 #$n" "$out" "the old kind grants no missing-kind exemption"
contains "V14 #$n queued with no priority label" "$out" "the old kind grants no missing-priority exemption"
python3 - "$FAKEGH_STATE" "$n" <<'PY'
import json, sys
p, n = sys.argv[1], int(sys.argv[2]); d = json.load(open(p))
for i in d["issues"]:
    if i["number"] == n: i["labels"] = ["kind:intent"]
json.dump(d, open(p, "w"), indent=1)
PY
"$queue" kind --issue "$n" --to kind:intent >/dev/null 2>&1
check "the old kind stays refused as a target" "$?" "1"
out=$("$queue" kind --issue "$n" --to kind:epic 2>&1); check "the kind command retags to kind:epic" "$?" "0"
check "the retagged parent carries only kind:epic" "$(labels_of_issue "$n")" "kind:epic"
out=$("$queue" verify 2>&1); check "verify is clean after the retag" "$?" "0"
"$queue" kind --issue 2 --to kind:epic >/dev/null 2>&1
check "a second kind swaps out, never stacks" "$(jq -r '[.issues[] | select(.number==2) | .labels[] | select(startswith("kind:"))] | length' "$FAKEGH_STATE")" "1"
has "kind:epic" "$(labels_of_issue 2)" "issue 2 now carries the container kind"
ref=$("$queue" docs)
contains "kind:epic" "$ref" "the docs name the container kind"
contains "is the old container kind" "$ref" "the docs name the old kind as old"
contains "work-queue kind --issue" "$ref" "the docs name the human retag path"
case "$ref" in *"--label kind:intent"*) bad "the docs teach no new parent with the old kind" "$ref" ;; *) ok "the docs teach no new parent with the old kind" ;; esac
case "$ref" in *'epic `kind:intent`'*) bad "the docs name no epic with the old kind" "$ref" ;; *) ok "the docs name no epic with the old kind" ;; esac

echo "T156 the fake gh splits comma labels and logs calls"
newrepo; seed; "$queue" init >/dev/null
rm -f "$tmp/gh.log"
FAKEGH_LOG="$tmp/gh.log" gh issue edit 2 --add-label kind:bug,priority:low --remove-label kind:feature >/dev/null 2>&1
check "comma edit exits 0" "$?" "0"
has "kind:bug" "$(labels_of_issue 2)" "comma add landed"
has "priority:low" "$(labels_of_issue 2)" "second comma add landed"
hasnt "kind:feature" "$(labels_of_issue 2)" "comma remove landed"
check "call log holds the edit" "$(grep -c 'issue edit 2' "$tmp/gh.log")" "1"

echo "T152 harness markers follow one ordered table"
newrepo; seed; "$queue" init >/dev/null
for n in 7 8 9 10 11 12 13 14 15 16; do add_issue "$n"; done
probe_marker "PI_ROAM=1" pi-roam 7
probe_marker "KILO_PID=4242" kilo-code 8
probe_marker "CODEX_SESSION_ID=codex-sess-a" codex 9
probe_marker "CODEX_VERSION=present" codex 10
probe_marker "QWEN_CODE_CLI=1" qwen-code 11
probe_marker "AGENT=goose" goose 12
probe_marker "GOOSE_TERMINAL=1" goose 13
probe_marker "PI_ROAM=1" pi-roam 14 "PI_CODING_AGENT=1"
probe_marker "PI_ROAM=1" pi-roam 15 "AI_AGENT=pi"
probe_marker "KILO_PID=4242" kilo-code 16 "OPENCODE=1"


echo "T153 the session line follows the harness then the fallbacks"
newrepo; seed; "$queue" init >/dev/null
for n in 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 22; do add_issue "$n"; done
probe_session() { # $1 harness, $2 session id or "", $3 issue, rest "VAR=value": claim and check both lines
  local want=$1 want_session=$2 n=$3; shift 3
  probe_claim "$n" "$@"
  local body; body=$(last_comment "$n")
  case "$body" in *"- harness: $want"*) ok "session probe $* names $want" ;; *) bad "session probe $* names $want" "$body" ;; esac
  if [ -n "$want_session" ]; then
    case "$body" in *"- session: $want_session"*) ok "session probe $* carries $want_session" ;; *) bad "session probe $* carries $want_session" "$body" ;; esac
  else
    case "$body" in *"- session:"*) bad "session probe $* omits the session line" "$body" ;; *) ok "session probe $* omits the session line" ;; esac
  fi
}
probe_session pi-roam roam-sess 7 "PI_ROAM=1" "PI_ROAM_SESSION_ID=roam-sess"
probe_session claude-code claude-sess 8 "CLAUDECODE=1" "CLAUDE_CODE_SESSION_ID=claude-sess"
probe_session codex codex-sess 9 "CODEX_SESSION_ID=codex-sess"
probe_session qwen-code qwen-sess 10 "QWEN_CODE_CLI=1" "QWEN_CODE_SESSION_ID=qwen-sess"
probe_session goose goose-sess 11 "AGENT=goose" "AGENT_SESSION_ID=goose-sess"
probe_session copilot-cli copilot-sess 12 "COPILOT_CLI=1" "COPILOT_AGENT_SESSION_ID=copilot-sess"
probe_session pi pi-sess 13 "PI_CODING_AGENT=1" "PI_SESSION_ID=pi-sess"
probe_session opencode opencode-sess 14 "OPENCODE=1" "OPENCODE_SESSION_ID=opencode-sess"
probe_session claude-code own-sess 15 "CLAUDECODE=1" "CLAUDE_CODE_SESSION_ID=own-sess" "PI_SESSION_ID=pi-fallback"
probe_session codex own-codex 16 "CODEX_SESSION_ID=own-codex" "PI_SESSION_ID=pi-fallback"
probe_session unknown pi-wins 17 "PI_SESSION_ID=pi-wins" "OPENCODE_SESSION_ID=oc-loses"
probe_session kilo-code kilo-fallback 18 "KILO_PID=77" "PI_SESSION_ID=kilo-fallback"
probe_session kilo-code "" 19 "KILO_PID=77"
probe_session unknown "" 20
move_to_spec 21
claim_clean PI_ROAM=1 KILO_PID=77 PI_ROAM_SESSION_ID=own-sess PI_SESSION_ID=pi-sess OPENCODE_SESSION_ID=oc-sess \
  "$queue" claim --stage agent:spec --issue 21 --harness goose --session flag-sess >/dev/null 2>&1
c=$(last_comment 21)
case "$c" in *"- harness: goose"*) ok "the harness flag beats PI_ROAM and KILO_PID" ;; *) bad "the harness flag beats PI_ROAM and KILO_PID" "$c" ;; esac
case "$c" in *"- session: flag-sess"*) ok "the session flag beats every session variable" ;; *) bad "the session flag beats every session variable" "$c" ;; esac
move_to_spec 22
claim_clean PI_ROAM=1 PI_ROAM_SESSION_ID=own-sess PI_SESSION_ID=pi-sess OPENCODE_SESSION_ID=oc-sess \
  "$queue" claim --stage agent:spec --issue 22 --session flag-sess >/dev/null 2>&1
c=$(last_comment 22)
case "$c" in *"- harness: pi-roam"*) ok "the Pi Roam marker still names the harness beside a session flag" ;; *) bad "the Pi Roam marker still names the harness beside a session flag" "$c" ;; esac
case "$c" in *"- session: flag-sess"*) ok "the session flag beats the Pi Roam session variable" ;; *) bad "the session flag beats the Pi Roam session variable" "$c" ;; esac


echo "T154 claim_clean clears every marker and session variable"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
ambient_all() { # export every harness marker and session variable with a test value
  export PI_ROAM=1 PI_ROAM_SESSION_ID=s1 KILO_PID=11 PI_CODING_AGENT=1 AI_AGENT=pi \
    PI_SESSION_ID=s2 CLAUDECODE=1 CLAUDE_CODE_SESSION_ID=s3 CODEX_SESSION_ID=s4 \
    CODEX_VERSION=9 OPENCODE=1 OPENCODE_SESSION_ID=s5 COPILOT_CLI=1 \
    COPILOT_AGENT_SESSION_ID=s6 QWEN_CODE_CLI=1 QWEN_CODE_SESSION_ID=s7 AGENT=goose \
    AGENT_SESSION_ID=s8 GOOSE_TERMINAL=1
}
clear_ambient() { # drop the variables ambient_all exports
  unset PI_ROAM PI_ROAM_SESSION_ID KILO_PID PI_CODING_AGENT AI_AGENT PI_SESSION_ID \
    CLAUDECODE CLAUDE_CODE_SESSION_ID CODEX_SESSION_ID CODEX_VERSION OPENCODE \
    OPENCODE_SESSION_ID COPILOT_CLI COPILOT_AGENT_SESSION_ID QWEN_CODE_CLI \
    QWEN_CODE_SESSION_ID AGENT AGENT_SESSION_ID GOOSE_TERMINAL
}
ambient_all
claim_clean "$queue" claim --stage agent:spec --issue 2 >/dev/null 2>&1
clear_ambient
body=$(last_comment 2)
case "$body" in *"- harness: unknown"*) ok "the all-ambient claim reads unknown" ;; *) bad "the all-ambient claim reads unknown" "$body" ;; esac
case "$body" in *"- session:"*) bad "the all-ambient claim omits the session line" "$body" ;; *) ok "the all-ambient claim omits the session line" ;; esac
for name in PI_ROAM PI_ROAM_SESSION_ID KILO_PID PI_CODING_AGENT AI_AGENT PI_SESSION_ID CLAUDECODE CLAUDE_CODE_SESSION_ID CODEX_SESSION_ID CODEX_VERSION OPENCODE OPENCODE_SESSION_ID COPILOT_CLI COPILOT_AGENT_SESSION_ID QWEN_CODE_CLI QWEN_CODE_SESSION_ID AGENT AGENT_SESSION_ID GOOSE_TERMINAL; do
  export "$name=1"
  out=$(claim_clean sh -c "printf '%s' \"\${$name}\"")
  unset "$name"
  check "claim_clean unsets $name" "$out" ""
done
probe_claim 5 "ZED_TERM=true" "TERM_PROGRAM=zed"
body=$(last_comment 5)
case "$body" in *"- harness: unknown"*) ok "a Zed terminal reads unknown" ;; *) bad "a Zed terminal reads unknown" "$body" ;; esac
case "$body" in *"- session:"*) bad "a Zed terminal claim omits the session line" "$body" ;; *) ok "a Zed terminal claim omits the session line" ;; esac


echo "T155 the docs name every harness and the session order"
out=$("$queue" docs 2>&1)
check "docs exits 0" "$?" "0"
for name in pi-roam kilo-code pi claude-code codex opencode copilot-cli qwen-code goose unknown; do
  contains "\`$name\`" "$out" "the docs name the harness $name"
done
contains "The session line takes the first non-empty source in this order" "$out" "the docs state the session order"
contains "The \`--session\` flag" "$out" "the docs name the session flag first"
contains "PI_ROAM_SESSION_ID" "$out" "the docs name the Pi Roam session variable"
contains "KILO_PID" "$out" "the docs name the Kilo Code marker"
contains "CODEX_VERSION" "$out" "the docs name the Codex version marker"
contains "Zed" "$out" "the docs name the excluded Zed terminal"
contains "work-queue docs" "$(cat "$here/../README.md")" "the README points at the docs"
contains "marker table" "$(cat "$here/../README.md")" "the README names the marker table source"
echo "T157 project edit_labels syncs the board once"
newrepo; seed; "$queue" init >/dev/null
jq '.issues[1].labels = ["agent:plan","kind:feature","priority:normal"] | .project = {"items": {"2": {"item_id": "PVTI_2", "status": "Agent: Plan", "estimate": 3, "release": "2026-01-15", "assignees": []}}}' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
proj() { QUEUE_TRACKER=github-project QUEUE_PROJECT_OWNER=example-org QUEUE_PROJECT_NUMBER=7 FAKEGH_SCOPES="repo,project" "$@"; }
out=$(proj env PYTHONPATH="$here/.." python3 -c '
from work_queue.project import GitHubProjectTracker
t = GitHubProjectTracker()
t.preflight()
t.edit_labels(2, ["agent:spec"], ["agent:plan"], False)
print("labels:", " ".join(t.get_issue(2)["labels"]))
' 2>&1)
check "project edit_labels exits 0" "$?" "0"
has "agent:spec" "$(labels_of_issue 2)" "combined add landed"
hasnt "agent:plan" "$(labels_of_issue 2)" "combined remove landed"
check "board status follows the swap" "$(jq -r '.project.items["2"].status' "$FAKEGH_STATE")" "Agent: Spec"
check "one board status write landed" "$(jq '[.project.mutations[] | select(.operation == "setStatus")] | length' "$FAKEGH_STATE")" "1"

echo "T158 ensure creates only missing labels on a move"
newrepo; seed; "$queue" init >/dev/null
rm -f "$tmp/gh.log"
FAKEGH_LOG="$tmp/gh.log" "$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
check "settled move exits 0" "$?" "0"
check "settled move makes no label create" "$(grep -c '^label create' "$tmp/gh.log")" "0"
check "settled move lists labels once" "$(grep -c '^label list' "$tmp/gh.log")" "1"
jq 'del(.labels[] | select(.name == "priority:low"))' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
rm -f "$tmp/gh.log"
FAKEGH_LOG="$tmp/gh.log" "$queue" move --issue 2 --to human:triage --reason probe >/dev/null 2>&1
check "move with a missing label exits 0" "$?" "0"
check "one label create lands" "$(grep -c '^label create' "$tmp/gh.log")" "1"
check "the created label is the missing one" "$(grep -c '^label create priority:low' "$tmp/gh.log")" "1"
python3 - "$FAKEGH_STATE" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for l in d["labels"]:
    if l["name"] == "kind:bug":
        l["color"] = "000000"
json.dump(d, open(p, "w"), indent=1)
PY
"$queue" init >/dev/null 2>&1
check "init repairs label colours" "$(jq -r '.labels[] | select(.name == "kind:bug") | .color' "$FAKEGH_STATE")" "D73A4A"

echo "T159 a queue move swaps labels in one combined edit"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
rm -f "$tmp/gh.log"
FAKEGH_LOG="$tmp/gh.log" "$queue" move --issue 2 --to human:triage --reason probe >/dev/null 2>&1
check "queue move exits 0" "$?" "0"
check "one combined label edit lands" "$(grep -E -c '^issue edit 2 .*--add-label' "$tmp/gh.log")" "1"
check "the edit adds the target" "$(grep -c -- '--add-label human:triage' "$tmp/gh.log")" "1"
check "the edit removes the old rung" "$(grep -c -- '--remove-label agent:spec' "$tmp/gh.log")" "1"
has "human:triage" "$(labels_of_issue 2)" "target label landed"
hasnt "agent:spec" "$(labels_of_issue 2)" "old rung label left"

echo "T160 a failed first edit retries and lands"
newrepo; seed; "$queue" init >/dev/null
rm -f "$tmp/gh.log"
out=$(FAKEGH_LOG="$tmp/gh.log" FAKEGH_EDIT_FAIL_TIMES=1 "$queue" move --issue 2 --to agent:spec 2>&1)
check "retried move exits 0" "$?" "0"
check "two label edits ran" "$(grep -E -c '^issue edit 2 .*--add-label' "$tmp/gh.log")" "2"
has "agent:spec" "$(labels_of_issue 2)" "target label landed after retry"

echo "T161 a stale read-back polls through"
newrepo; seed; "$queue" init >/dev/null
rm -f "$tmp/gh.log"
out=$(FAKEGH_LOG="$tmp/gh.log" FAKEGH_STALE_LABEL_READS=2 "$queue" move --issue 2 --to agent:spec 2>&1)
check "polled move exits 0" "$?" "0"
check "one label edit ran" "$(grep -E -c '^issue edit 2 .*--add-label' "$tmp/gh.log")" "1"
has "agent:spec" "$(labels_of_issue 2)" "target label landed"

echo "T162 a permanent edit failure prints the gh error"
newrepo; seed; "$queue" init >/dev/null
out=$(FAKEGH_EDIT_FAIL=1 "$queue" move --issue 2 --to agent:spec 2>&1)
check "failed move exits 3" "$?" "3"
contains "gh exit 4" "$out" "failure names the gh exit code"
contains "fake gh: forced edit failure" "$out" "failure prints the gh error text"
contains "did not land" "$out" "failure names the labels"

echo "T163 kind and priority swap in one combined edit"
newrepo; seed; "$queue" init >/dev/null
rm -f "$tmp/gh.log"
FAKEGH_LOG="$tmp/gh.log" "$queue" kind --issue 2 --to kind:bug >/dev/null 2>&1
check "kind change exits 0" "$?" "0"
check "one kind edit lands" "$(grep -E -c '^issue edit 2 ' "$tmp/gh.log")" "1"
check "kind edit adds the new kind" "$(grep -c -- '--add-label kind:bug' "$tmp/gh.log")" "1"
check "kind edit removes the old kind" "$(grep -c -- '--remove-label kind:feature' "$tmp/gh.log")" "1"
check "one kind label stands" "$(jq -r '[.issues[] | select(.number == 2) | .labels[] | select(startswith("kind:"))] | join(" ")' "$FAKEGH_STATE")" "kind:bug"
rm -f "$tmp/gh.log"
FAKEGH_LOG="$tmp/gh.log" "$queue" priority --issue 2 --to priority:high >/dev/null 2>&1
check "priority change exits 0" "$?" "0"
check "one priority edit lands" "$(grep -E -c '^issue edit 2 ' "$tmp/gh.log")" "1"
check "priority edit adds the new value" "$(grep -c -- '--add-label priority:high' "$tmp/gh.log")" "1"
check "priority edit removes the old value" "$(grep -c -- '--remove-label priority:normal' "$tmp/gh.log")" "1"
check "one priority label stands" "$(jq -r '[.issues[] | select(.number == 2) | .labels[] | select(startswith("priority:"))] | join(" ")' "$FAKEGH_STATE")" "priority:high"

echo "T164 close swaps labels in one combined edit"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
rm -f "$tmp/gh.log"
FAKEGH_LOG="$tmp/gh.log" "$queue" close --issue 2 --reason deferred >/dev/null 2>&1
check "deferred close exits 0" "$?" "0"
check "one deferred edit lands" "$(grep -E -c '^issue edit 2 ' "$tmp/gh.log")" "1"
check "deferred edit adds deferred" "$(grep -c -- '--add-label deferred' "$tmp/gh.log")" "1"
check "deferred edit removes the queue label" "$(grep -c -- '--remove-label agent:spec' "$tmp/gh.log")" "1"
has "deferred" "$(labels_of_issue 2)" "deferred label landed"
hasnt "agent:spec" "$(labels_of_issue 2)" "queue label left"

newrepo; seed; "$queue" init >/dev/null
jq '.issues[4].labels += ["agent:spec"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
rm -f "$tmp/gh.log"
FAKEGH_LOG="$tmp/gh.log" "$queue" close --issue 5 --reason done >/dev/null 2>&1
check "plain close exits 0" "$?" "0"
check "one close edit lands" "$(grep -E -c '^issue edit 5 .*--remove-label' "$tmp/gh.log")" "1"
check "close edit removes the queue label" "$(grep -c -- '--remove-label agent:spec' "$tmp/gh.log")" "1"
hasnt "deferred" "$(labels_of_issue 5)" "no deferred label on a plain close"

echo "T165 a move reads the issue once before writes"
newrepo; seed; "$queue" init >/dev/null
jq '.issues[1].assignees = ["someone"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
rm -f "$tmp/gh.log"
FAKEGH_LOG="$tmp/gh.log" "$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
check "snapshot move exits 0" "$?" "0"
check "two issue views ran" "$(grep -c '^issue view 2' "$tmp/gh.log")" "2"
total=$(grep -c . "$tmp/gh.log")
if [ "$total" -le 9 ]; then ok "total gh calls stay single figure ($total)"; else bad "total gh calls stay single figure ($total)" "want at most 9 calls"; fi
check "assignees cleared from the snapshot" "$(field 2 assignees)" ""
has "agent:spec" "$(labels_of_issue 2)" "target label landed"

echo "T166 move prints phase timings under a budget"
newrepo; seed; "$queue" init >/dev/null
out=$("$queue" move --issue 2 --to agent:spec 2>&1)
check "timed move exits 0" "$?" "0"
contains "move phase gates:" "$out" "gates timing printed"
contains "move phase labels:" "$out" "labels timing printed"
contains "move phase assignees:" "$out" "assignees timing printed"
contains "move total:" "$out" "total timing printed"

newrepo; seed; "$queue" init >/dev/null
jq '.issues[1].assignees = ["someone"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$(WORK_QUEUE_MOVE_BUDGET_SECONDS=0 "$queue" move --issue 2 --to agent:spec 2>&1)
check "over-budget move exits 3" "$?" "3"
contains "budget exceeded" "$out" "stop names the budget"
contains "move phase gates:" "$out" "timings print before the stop"
hasnt "agent:spec" "$(labels_of_issue 2)" "no label landed after the stop"
check "assignee untouched after the stop" "$(field 2 assignees)" "someone"

out=$(WORK_QUEUE_MOVE_BUDGET_SECONDS=abc "$queue" move --issue 2 --to agent:spec 2>&1)
check "bad budget exits 1" "$?" "1"
contains "WORK_QUEUE_MOVE_BUDGET_SECONDS" "$out" "refusal names the variable"

out=$(WORK_QUEUE_MOVE_BUDGET_SECONDS=nan "$queue" move --issue 2 --to agent:spec 2>&1)
check "nan budget exits 1" "$?" "1"
contains "WORK_QUEUE_MOVE_BUDGET_SECONDS" "$out" "nan refusal names the variable"

out=$(WORK_QUEUE_MOVE_BUDGET_SECONDS=-1 "$queue" move --issue 2 --to agent:spec 2>&1)
check "negative budget exits 1" "$?" "1"
contains "WORK_QUEUE_MOVE_BUDGET_SECONDS" "$out" "negative refusal names the variable"

echo "T167 docs name the combined swap and the move budget"
ref=$("$queue" docs)
contains "WORK_QUEUE_MOVE_BUDGET_SECONDS" "$ref" "docs name the budget variable"
contains "One edit per swap" "$ref" "docs name the combined swap"
contains "creates absent labels only" "$ref" "docs name the ensure rule"
check "README names the budget variable" "$(grep -c 'WORK_QUEUE_MOVE_BUDGET_SECONDS' "$here/../README.md")" "1"

echo "vocabulary and tracker bot seam"
newrepo; seed; "$queue" init >/dev/null; check "init exit" "$?" "0"
has "human:approve" "$(jq -r '[.labels[].name]|join(" ")' "$FAKEGH_STATE")" "init creates the approval label"
out=$(PYTHONPATH="$here/.." python3 -c 'from work_queue.github import GitHubTracker; t = GitHubTracker(); print(t.is_bot_login("ci[bot]"), t.is_bot_login("chew-test"))')
check "github backend flags a bot login only" "$out" "True False"
out=$(PYTHONPATH="$here/..:$here" python3 -c 'from memory_tracker import MemoryTracker; t = MemoryTracker(); print(t.is_bot_login("ci[bot]"), t.is_bot_login("chew-test"))')
check "memory backend flags a bot login only" "$out" "True False"

echo "approval marker and command"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: appr\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/appr.md
marker_on 2 '<!-- spec: appr -->


## Problem Statement
x

## Success Criteria
x
'
"$queue" move --issue 2 --to human:approve --reason "test approval" >/dev/null 2>&1
acount() { jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- approve:"))] | length' "$FAKEGH_STATE"; }
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/appr.md --dry-run 2>&1); check "approve dry run exits 0" "$?" "0"
check "dry run posted no marker" "$(acount)" "0"
has "human:approve" "$(labels_of_issue 2)" "dry run moved nothing"
out=$(FAKEGH_LOGIN='ci[bot]' "$queue" approve-spec --issue 2 --spec .ai/specs/appr.md 2>&1); check "bot login exits 1" "$?" "1"
contains "bot" "$out" "bot refusal names the login kind"
check "bot run posted nothing" "$(acount)" "0"
printf -- '---\ntopic: appr\nstatus: draft\ngate: passed\nissue: 2\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/appr-draft.md
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/appr-draft.md 2>&1); check "draft spec exits 1" "$?" "1"
contains "not 'ready'" "$out" "draft refusal names the status"
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/appr.md 2>&1); check "approve exits 0" "$?" "0"
has "agent:plan" "$(labels_of_issue 2)" "approval routes to agent:plan"
check "one approval marker" "$(acount)" "1"
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/appr.md 2>&1); check "repeat approve exits 0" "$?" "0"
contains "already approved" "$out" "repeat approval is a no-op"
check "still one approval marker" "$(acount)" "1"
jq '.issues[1].blocked_by = [5]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/appr.md 2>&1); check "blocked approve exits 1" "$?" "1"
contains "blocked" "$out" "blocked refusal names the blocker"
jq '.issues[1].blocked_by = []' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
printf -- '---\ntopic: appr\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\nrevision: 1\n---\n\n## Problem Statement\nchanged\n\n## Success Criteria\nx\n' > .ai/specs/appr.md
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/appr.md 2>&1); check "drifted spec exits 1" "$?" "1"
contains "drift" "$out" "drift refusal names the drift"

echo "publishing waits for approval before planning"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: routeone\nstatus: ready\ngate: passed\nissue: 0\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/routeone.md
out=$("$queue" publish-spec --spec .ai/specs/routeone.md --new --kind kind:feature --priority priority:normal 2>&1); check "publish new exits 0" "$?" "0"
has "human:approve" "$(labels_of_issue 20)" "new issue waits at human:approve"
hasnt "agent:plan" "$(labels_of_issue 20)" "new issue is not at agent:plan"
contains "route: human:approve" "$out" "report names the approval route"
contains "next: work-queue approve-spec" "$out" "report names the approval command"
out=$("$queue" move --issue 20 --to agent:plan --spec .ai/specs/routeone.md 2>&1); check "move without approval exits 1" "$?" "1"
contains "approve-spec" "$out" "move refusal names approve-spec"
has "human:approve" "$(labels_of_issue 20)" "refused move changed nothing"
out=$("$queue" claim --stage agent:plan --issue 20 2>&1); check "claim without approval exits 1" "$?" "1"
out=$("$queue" approve-spec --issue 20 --spec .ai/specs/routeone.md 2>&1); check "approve exits 0" "$?" "0"
has "agent:plan" "$(labels_of_issue 20)" "approval routes to agent:plan"
out=$(claim_clean "$queue" claim --stage agent:plan --issue 20 2>&1); check "claim after approval exits 0" "$?" "0"
contains "claimed #20" "$out" "claim after approval lands"
out=$("$queue" publish-spec --spec .ai/specs/routeone.md --issue 20 2>&1); check "identical repeat exits 0" "$?" "0"
contains "route: agent:plan" "$out" "identical repeat keeps the approved rung"
printf -- '---\ntopic: routeone\nstatus: ready\ngate: passed\nissue: 20\nspec_in: body\nrevision: 1\n---\n\n## Problem Statement\nchanged\n\n## Success Criteria\nx\n' > .ai/specs/routeone.md
out=$("$queue" publish-spec --spec .ai/specs/routeone.md --issue 20 2>&1); check "changed repeat exits 0" "$?" "0"
has "human:approve" "$(labels_of_issue 20)" "changed repeat returns to approval"
printf -- '---\ntopic: routetwo\nstatus: ready\ngate: passed\nissue: 2\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/routetwo.md
out=$("$queue" publish-spec --spec .ai/specs/routetwo.md --issue 2 2>&1); check "publish existing exits 0" "$?" "0"
has "human:approve" "$(labels_of_issue 2)" "existing issue waits at human:approve"
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/routetwo.md >/dev/null 2>&1); check "approve existing exits 0" "$?" "0"
has "agent:plan" "$(labels_of_issue 2)" "existing issue routes after approval"

echo "verify and reconcile approval drift"
newrepo; seed; "$queue" init >/dev/null
"$queue" move --issue 2 --to agent:spec >/dev/null 2>&1
printf -- '---\ntopic: driftone\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/driftone.md
marker_on 2 '<!-- spec: driftone -->


## Problem Statement
x

## Success Criteria
x
'
"$queue" reconcile >/dev/null 2>&1
has "human:approve" "$(labels_of_issue 2)" "reconcile routes an unapproved ready spec to approval"
check "reconcile wrote no approval marker" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- approve:"))] | length' "$FAKEGH_STATE")" "0"
jq '.issues[1].labels = ["agent:plan","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$("$queue" verify 2>&1); contains "V19 #2" "$out" "verify reports a plan rung with no approval"
"$queue" reconcile >/dev/null 2>&1
has "human:approve" "$(labels_of_issue 2)" "reconcile routes a plan rung with no approval back"
"$queue" move --issue 2 --to human:approve --reason "test approval" >/dev/null 2>&1
"$queue" approve-spec --issue 2 --spec .ai/specs/driftone.md >/dev/null 2>&1; check "approve after drift exits 0" "$?" "0"
case "$("$queue" verify 2>&1)" in *"V19 #2"*|*"V5 #2"*) bad "verify is clean after approval" ;; *) ok "verify is clean after approval" ;; esac
rm .ai/specs/driftone.md
"$queue" reconcile >/dev/null 2>&1
has "agent:plan" "$(labels_of_issue 2)" "reconcile keeps an approved plan rung after spec loss"
check "reconcile recovered the spec file" "$(ls .ai/specs/*.md | wc -l | tr -d ' ')" "1"
jq '.issues[1].labels = ["agent:spec","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
no_approval_comments=$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | contains("no valid human approval"))] | length' "$FAKEGH_STATE")
"$queue" reconcile >/dev/null 2>&1
has "agent:plan" "$(labels_of_issue 2)" "reconcile routes an approved spec at agent:spec to agent:plan"
check "reconcile posts no no-approval comment for an approved spec" "$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | contains("no valid human approval"))] | length' "$FAKEGH_STATE")" "$no_approval_comments"

echo "build gates require current approval"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: appr\nstatus: ready\ngate: passed\nissue: 2\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/appr.md
"$queue" publish-spec --spec .ai/specs/appr.md --issue 2 >/dev/null 2>&1
mkdir -p .ai/plans/2026-01-01-buildgate
printf -- '---\nissue: 2\n---\n\n# plan\n' > .ai/plans/2026-01-01-buildgate/00-index.md
(cd .ai/plans/2026-01-01-buildgate && sha256sum 00-index.md > SEAL.sha256)
out=$("$queue" move --issue 2 --to agent:build --plan .ai/plans/2026-01-01-buildgate/00-index.md 2>&1); check "build move without approval exits 1" "$?" "1"
contains "human:approve" "$out" "build refusal names the recovery rung"
has "human:approve" "$(labels_of_issue 2)" "refused build move changed nothing"
out=$("$queue" claim --stage agent:build --issue 2 2>&1); check "build claim without approval exits 1" "$?" "1"
"$queue" approve-spec --issue 2 --spec .ai/specs/appr.md >/dev/null 2>&1; check "approve exits 0" "$?" "0"
out=$("$queue" move --issue 2 --to agent:build --plan .ai/plans/2026-01-01-buildgate/00-index.md 2>&1); check "build move after approval exits 0" "$?" "0"
has "agent:build" "$(labels_of_issue 2)" "approved build move lands"
out=$(claim_clean "$queue" claim --stage agent:build --issue 2 2>&1); check "build claim after approval exits 0" "$?" "0"
"$queue" release --issue 2 --reason "test stale approval" >/dev/null 2>&1
printf -- '---\ntopic: appr\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\nrevision: 1\n---\n\n## Problem Statement\nchanged\n\n## Success Criteria\nx\n' > .ai/specs/appr.md
"$queue" sync-spec --spec .ai/specs/appr.md >/dev/null 2>&1
out=$("$queue" claim --stage agent:build --issue 2 2>&1); check "stale approval claim exits 1" "$?" "1"
out=$("$queue" verify 2>&1); contains "V19 #2" "$out" "verify reports V19 at the build rung"

echo "approval comment shows one visible line"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: visline\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/visline.md
marker_on 2 '<!-- spec: visline -->


## Problem Statement
x

## Success Criteria
x
'
"$queue" move --issue 2 --to human:approve --reason "test approval" >/dev/null 2>&1
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/visline.md 2>&1); check "approve exits 0" "$?" "0"
body=$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- approve:"))] | last | .body' "$FAKEGH_STATE")
first=$(printf '%s\n' "$body" | sed -n 1p)
second=$(printf '%s\n' "$body" | sed -n 2p)
check "visible line names the approver only" "$second" "Approved by chew-test."
check "comment has two lines" "$(printf '%s\n' "$body" | wc -l | tr -d ' ')" "2"
contains "<!-- approve: rev=1 spec=visline.md sha256:" "$first" "marker line keeps its fields"
case "$second" in *sha256*|*visline*|*rev=*) bad "visible line repeats no hash topic or revision" "$second" ;; *) ok "visible line repeats no hash topic or revision" ;; esac

echo "approve writes the approved field"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: localfield\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/localfield.md
marker_on 2 '<!-- spec: localfield -->


## Problem Statement
x

## Success Criteria
x
'
"$queue" move --issue 2 --to human:approve --reason "test approval" >/dev/null 2>&1
check "unapproved spec has no approved field" "$(grep -c '^approved:' .ai/specs/localfield.md)" "0"
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/localfield.md --dry-run 2>&1); check "dry run exits 0" "$?" "0"
check "dry run writes no field" "$(grep -c '^approved:' .ai/specs/localfield.md)" "0"
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/localfield.md 2>&1); check "approve exits 0" "$?" "0"
check "approved field names the approver" "$(grep -c '^approved: chew-test$' .ai/specs/localfield.md)" "1"
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/localfield.md 2>&1); check "repeat approve exits 0" "$?" "0"
contains "already approved" "$out" "frontmatter write kept the marker valid"

echo "repeat approve backfills the approved field"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: backfill\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/backfill.md
marker_on 2 '<!-- spec: backfill -->


## Problem Statement
x

## Success Criteria
x
'
approval_on 2 .ai/specs/backfill.md
grep -v '^approved:' .ai/specs/backfill.md > "$tmp/backfill.tmp" && cp "$tmp/backfill.tmp" .ai/specs/backfill.md
jq '.issues[1].labels = ["agent:plan","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
bcount() { jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- approve:"))] | length' "$FAKEGH_STATE"; }
check "seeded approval has no field yet" "$(grep -c '^approved:' .ai/specs/backfill.md)" "0"
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/backfill.md --dry-run 2>&1); check "dry repeat exits 0" "$?" "0"
check "dry repeat writes no field" "$(grep -c '^approved:' .ai/specs/backfill.md)" "0"
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/backfill.md 2>&1); check "repeat approve exits 0" "$?" "0"
contains "already approved" "$out" "repeat approve names the no-op"
check "backfill wrote the marker login" "$(grep -c '^approved: chew-test$' .ai/specs/backfill.md)" "1"
check "backfill posted no second marker" "$(bcount)" "1"
sed -i 's/^approved: chew-test$/approved: someone-else/' .ai/specs/backfill.md
"$queue" approve-spec --issue 2 --spec .ai/specs/backfill.md >/dev/null 2>&1
check "wrong field corrected to marker login" "$(grep -c '^approved: chew-test$' .ai/specs/backfill.md)" "1"
jq '.issues[1].labels = ["agent:build","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
grep -v '^approved:' .ai/specs/backfill.md > "$tmp/backfill.tmp" && cp "$tmp/backfill.tmp" .ai/specs/backfill.md
out=$("$queue" approve-spec --issue 2 --spec .ai/specs/backfill.md 2>&1); check "build rung repeat exits 0" "$?" "0"
check "build rung backfill wrote the field" "$(grep -c '^approved: chew-test$' .ai/specs/backfill.md)" "1"
check "still one marker" "$(bcount)" "1"

echo "reject removes the approved field"
revise_fixture
grep -v '^approved:' .ai/specs/two.md > "$tmp/two.noapproved" && cp "$tmp/two.noapproved" .ai/specs/two.md
awk 'NR>1 && /^---$/{print "approved: chew-test"} {print}' .ai/specs/two.md > "$tmp/two.approved" && cp "$tmp/two.approved" .ai/specs/two.md
check "fixture spec carries the field" "$(grep -c '^approved: chew-test$' .ai/specs/two.md)" "1"
out=$("$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved" 2>&1); check "revise exits 0" "$?" "0"
check "field removed by reject" "$(grep -c '^approved:' .ai/specs/two.md)" "0"
check "status became draft" "$(grep -c '^status: draft$' .ai/specs/two.md)" "1"
out=$("$queue" revise-spec --issue 2 --spec .ai/specs/two.md --reason "the input moved" 2>&1); check "reject retry exits 0" "$?" "0"
check "field stays removed on retry" "$(grep -c '^approved:' .ai/specs/two.md)" "0"

echo "verify reports an approved field mismatch"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: vfield\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/vfield.md
marker_on 2 '<!-- spec: vfield -->


## Problem Statement
x

## Success Criteria
x
'
approval_on 2 .ai/specs/vfield.md
jq '.issues[1].labels = ["agent:plan","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
case "$("$queue" verify 2>&1)" in *"V20 #2"*) bad "matching field gives no V20" "" ;; *) ok "matching field gives no V20" ;; esac
grep -v '^approved:' .ai/specs/vfield.md > "$tmp/vfield.tmp" && cp "$tmp/vfield.tmp" .ai/specs/vfield.md
out=$("$queue" verify 2>&1); contains "V20 #2" "$out" "missing field reported"
contains "no approved field" "$out" "missing field named"
contains "fix: work-queue approve-spec --issue 2 --spec .ai/specs/vfield.md" "$out" "missing field names its fix"
sed -i 's/^gate: passed$/gate: passed\napproved: someone-else/' .ai/specs/vfield.md
out=$("$queue" verify 2>&1); contains "V20 #2" "$out" "wrong login reported"
contains "approved field names someone-else" "$out" "wrong login named"

newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: vfalse\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/vfalse.md
marker_on 2 '<!-- spec: vfalse -->


## Problem Statement
x

## Success Criteria
x
'
awk 'NR>1 && /^---$/{print "approved: chew-test"} {print}' .ai/specs/vfalse.md > "$tmp/vfalse.tmp" && cp "$tmp/vfalse.tmp" .ai/specs/vfalse.md
jq '.issues[1].labels = ["agent:plan","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$("$queue" verify 2>&1); contains "V20 #2" "$out" "false field reported"
contains "approved field names chew-test but tracker approval is missing or invalid" "$out" "false field named"
contains "fix: work-queue reconcile" "$out" "false field names its fix"
jq '.issues[1].labels = ["agent:build","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$("$queue" verify 2>&1); contains "fix: remove the approved field from .ai/specs/vfalse.md by hand" "$out" "false field at build names manual removal"
hasnt "fix: work-queue reconcile" "$out" "false field at build does not name reconcile"
jq '.issues[1].labels = ["agent:plan","kind:feature","priority:normal"] | .issues[1].blocked_by = [3]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$("$queue" verify 2>&1); contains "fix: remove the approved field" "$out" "blocked false field names manual removal"
jq '.issues[1].labels = ["agent:plan"] | .issues[1].blocked_by = []' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
out=$("$queue" verify 2>&1); contains "fix: remove the approved field" "$out" "kind-less false field names manual removal"

echo "reconcile clears the approved field only on demote"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: reconclear\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/reconclear.md
marker_on 2 '<!-- spec: reconclear -->


## Problem Statement
x

## Success Criteria
x
'
awk 'NR>1 && /^---$/{print "approved: chew-test"} {print}' .ai/specs/reconclear.md > "$tmp/reconclear.tmp" && cp "$tmp/reconclear.tmp" .ai/specs/reconclear.md
jq '.issues[1].labels = ["agent:plan","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
"$queue" reconcile --dry-run >/dev/null 2>&1
check "dry reconcile keeps the field" "$(grep -c '^approved:' .ai/specs/reconclear.md)" "1"
"$queue" reconcile >/dev/null 2>&1
has "human:approve" "$(labels_of_issue 2)" "reconcile demoted the false approval"
check "demote removed the field" "$(grep -c '^approved:' .ai/specs/reconclear.md)" "0"
check "spec stays ready" "$(grep -c '^status: ready$' .ai/specs/reconclear.md)" "1"

approval_on 2 .ai/specs/reconclear.md
jq '.issues[1].labels = ["agent:spec","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
"$queue" reconcile >/dev/null 2>&1
has "agent:plan" "$(labels_of_issue 2)" "valid approval routes to plan"
check "valid path keeps one field" "$(grep -c '^approved: chew-test$' .ai/specs/reconclear.md)" "1"

echo "reconcile refuses a failed approved-field clear"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: reconfail\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/reconfail.md
marker_on 2 '<!-- spec: reconfail -->


## Problem Statement
x

## Success Criteria
x
'
awk 'NR>1 && /^---$/{print "approved: chew-test"} {print}' .ai/specs/reconfail.md > "$tmp/reconfail.tmp" && cp "$tmp/reconfail.tmp" .ai/specs/reconfail.md
jq '.issues[1].labels = ["agent:plan","kind:feature","priority:normal"]' "$FAKEGH_STATE" > "$tmp/state.edit" && cp "$tmp/state.edit" "$FAKEGH_STATE"
chmod 444 .ai/specs/reconfail.md
out=$("$queue" reconcile 2>&1); check "failed clear exits 3" "$?" "3"
contains "could not clear the approved field" "$out" "failed clear named"
has "agent:plan" "$(labels_of_issue 2)" "failed clear does not demote"
check "failed clear posts no comment" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "1"
chmod 644 .ai/specs/reconfail.md

echo "approval-hash prints the marker hash and writes nothing"
newrepo; seed; "$queue" init >/dev/null
printf -- '---\ntopic: hashcheck\nstatus: ready\ngate: passed\nissue: 2\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/hashcheck.md
cp .ai/specs/hashcheck.md "$tmp/hash-before.md"
out=$("$queue" approval-hash --issue 2 --spec .ai/specs/hashcheck.md 2>&1); check "unpublished hash exits 0" "$?" "0"
check "hash line length" "${#out}" "71"
case "$out" in sha256:*) ok "hash prefix" ;; *) bad "hash prefix" "$out" ;; esac
cmp -s "$tmp/hash-before.md" .ai/specs/hashcheck.md; check "hash run wrote no file" "$?" "0"
check "hash run posted no comment" "$(jq -r '.issues[] | select(.number==2) | .comments | length' "$FAKEGH_STATE")" "0"
out=$("$queue" approval-hash --issue 3 --spec .ai/specs/hashcheck.md 2>&1); check "wrong issue exits 1" "$?" "1"
contains "names issue 2, not #3" "$out" "wrong issue named"
cp .ai/specs/hashcheck.md outside.md
out=$("$queue" approval-hash --issue 2 --spec outside.md 2>&1); check "outside spec exits 1" "$?" "1"
contains "outside the specs directory" "$out" "outside spec named"
out=$("$queue" approval-hash --issue 2 --spec outside.md --outside-reason "test fixture" 2>&1); contains "sha256:" "$out" "outside reason honoured"
printf -- '---\ntopic: bighash\nstatus: ready\ngate: passed\nissue: 2\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/bighash.md
head -c 70000 /dev/zero | tr '\0' 'x' >> .ai/specs/bighash.md
out=$("$queue" approval-hash --issue 2 --spec .ai/specs/bighash.md 2>&1); check "oversize hash exits 1" "$?" "1"
contains "65536" "$out" "oversize limit named"
printf -- '---\ntopic: hashcheck\nstatus: ready\ngate: passed\nissue: 2\nspec_in: comment\nrevision: 1\n---\n\n## Problem Statement\nx\n\n## Success Criteria\nx\n' > .ai/specs/hashcheck.md
marker_on 2 '<!-- spec: hashcheck -->


## Problem Statement
x

## Success Criteria
x
'
"$queue" move --issue 2 --to human:approve --reason "test approval" >/dev/null 2>&1
before=$("$queue" approval-hash --issue 2 --spec .ai/specs/hashcheck.md)
"$queue" approve-spec --issue 2 --spec .ai/specs/hashcheck.md >/dev/null 2>&1
marker_hash=$(jq -r '.issues[] | select(.number==2) | [.comments[] | select(.body | startswith("<!-- approve:"))] | last | .body' "$FAKEGH_STATE" | grep -o 'sha256:[0-9a-f]*' | head -n 1)
check "printed hash equals marker hash" "$before" "$marker_hash"
out=$("$queue" --help 2>&1); contains "approval-hash --issue N --spec F" "$out" "help lists approval-hash"

echo "docs name the approved field and approval-hash"
ref=$("$queue" docs)
contains "approved: <login>" "$ref" "pipeline contract names the approved field"
contains "approval-hash" "$ref" "pipeline doc names approval-hash"
readme=$(cat "$here/../README.md")
contains "work-queue approval-hash --issue N --spec F" "$readme" "README usage lists approval-hash"
contains "reports V1–V20" "$readme" "README verify range names V20"

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
