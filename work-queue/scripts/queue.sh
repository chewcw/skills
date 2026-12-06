#!/usr/bin/env bash
# The only code in this repo that writes a GitHub label.
#
#   queue.sh init                                  create or repair the vocabulary
#   queue.sh icebox                                deferred work, one line per issue
#   queue.sh list --stage LABEL [--json]           open issues at that rung, frontier only
#   queue.sh claim --stage LABEL [--issue N] [--harness NAME] [--session NAME]
#                                                  take one item, print its artefact
#   queue.sh move --issue N --to LABEL [gates]      transition with the rung's gate
#   queue.sh park --issue N --to human:triage|human:info --reason TEXT
#   queue.sh kind --issue N --to kind:bug|kind:feature|kind:task
#                                                  record what the work is
#   queue.sh close --issue N --reason done|wontfix|dup [--note TEXT] [--of N] [--concept SLUG]
#   queue.sh reopen --issue N --reason TEXT        bring a closed issue back for triage
#   queue.sh verify [--json]                       drift, one line per finding
#   queue.sh reconcile                             repair drift from the artefacts
#   queue.sh triage --issue N                      context for the router; decides nothing
#   queue.sh migrate --map FILE                    one-shot old->new label mapping
#   queue.sh promote --file F                      turn an inbox capture into an issue
#
# Run from the target repo, or set GH_REPO=owner/name. --dry-run (or QUEUE_DRY_RUN=1)
# prints mutations instead of running them.
#
# Exit: 0 ok, 1 refused (gate or lost claim), 2 gh missing/not authenticated/no repo,
#       3 a label did not land or verify found drift.
set -euo pipefail

readonly VOCAB='
agent:spec|FBCA04|Scope settled; an agent writes the spec
agent:plan|1D76DB|Spec passed the readiness gate; an agent writes the plan
agent:build|0E8A16|Plan exists and is sealed; an agent implements it
human:triage|D93F0B|A human decides where this enters the flow
human:info|BFD4F2|Waiting on the reporter to answer
kind:intent|5319E7|Product intent; the epic indexes it
kind:bug|D73A4A|A defect: something is wrong
kind:feature|A2EEEF|A wanted change: new behaviour or capability
kind:task|C5DEF5|A chore: upkeep with no new behaviour
'

# Labels the script owns that are not queue labels. `deferred` marks a closed issue as
# "later" rather than "never". It never appears on an open issue.
readonly STATE_VOCAB='
deferred|6E7781|Not now; closed with a reason
'

# The kinds a queue item can carry. kind:intent is not one of them: it marks an
# epic, which is a container and never sits in the queue.
readonly ITEM_KINDS='kind:bug kind:feature kind:task'

# Labels this script does not own but must not flag as foreign. Add more with
# QUEUE_EXTRA_LABELS="label one,label two".
readonly ALLOWED="${QUEUE_EXTRA_LABELS:-}"

is_allowed() {
  case "$1" in
    bug|enhancement|documentation|duplicate|invalid|question|wontfix|dependencies|stale|deferred) return 0 ;;
    "good first issue"|"help wanted") return 0 ;;
  esac
  local e
  for e in ${ALLOWED//,/ }; do [ "$1" = "$e" ] && return 0; done
  return 1
}

readonly SPECS_DIR="${QUEUE_SPECS_DIR:-.ai/specs}"
readonly PLANS_DIR="${QUEUE_PLANS_DIR:-.ai/plans}"
readonly PLAN_INDEX="${QUEUE_PLAN_INDEX:-00-index.md}"
readonly SEAL_FILE="${QUEUE_SEAL_FILE:-SEAL.sha256}"
readonly INBOX_DIR="${QUEUE_INBOX_DIR:-.ai/inbox}"
readonly MAX_ISSUES="${QUEUE_MAX_ISSUES:-800}"
QUEUE_REPO="${GH_REPO:-}"
readonly TRIAGE_MARK='<!-- triage:'
readonly SPEC_MARK='<!-- spec:'

DRY="${QUEUE_DRY_RUN:-0}"

say()  { printf '%s\n' "$*"; }
warn() { printf 'warn: %s\n' "$*" >&2; }
die()  { printf 'error: %s\n' "$*" >&2; exit 1; }
envfail() { printf 'error: %s\n' "$*" >&2; exit 2; }
drift() { printf 'drift: %s\n' "$*" >&2; exit 3; }

# ---------------------------------------------------------------- vocabulary

vocab_names() {
  local n
  while IFS='|' read -r n _color _desc; do
    [ -n "$n" ] && printf '%s\n' "$n"
  done <<< "$VOCAB"
}

is_vocab() {
  local n
  while read -r n; do [ "$n" = "$1" ] && return 0; done < <(vocab_names)
  return 1
}

is_queue() {
  case "${1:-}" in agent:*|human:*) return 0 ;; esac
  return 1
}

has_label() { # $1 space-separated list, $2 label
  case " $1 " in *" $2 "*) return 0 ;; esac
  return 1
}

is_item_kind() { # $1 label -> 0 when it is one of the three queue kinds
  case " $ITEM_KINDS " in *" ${1:-} "*) return 0 ;; esac
  return 1
}

kind_in() { # $1 space-separated label list -> the item kind on it, or empty
  local q
  for q in $ITEM_KINDS; do
    has_label "$1" "$q" && { printf '%s' "$q"; return 0; }
  done
  return 0
}

# ---------------------------------------------------------------- gh helpers

need_gh() {
  command -v gh >/dev/null 2>&1 || envfail "gh is not installed. Write the artefacts only."
  gh auth status >/dev/null 2>&1 || envfail "gh is not authenticated. Write the artefacts only."
  if [ -z "$QUEUE_REPO" ]; then
    QUEUE_REPO=$(gh repo view --json nameWithOwner --jq '.nameWithOwner' 2>/dev/null) || QUEUE_REPO=''
    [ -n "$QUEUE_REPO" ] || envfail "no GitHub repo resolved. Write the artefacts only."
  fi
}

ghm() { # every mutating gh call goes through here
  if [ "$DRY" = 1 ]; then printf 'would: gh %s\n' "$*" >&2; return 0; fi
  gh "$@"
}

detect_harness() { # coding-agent markers set in subprocess shells. First match wins.
  if [ -n "${PI_CODING_AGENT:-}" ] || [ "${AI_AGENT:-}" = pi ]; then echo pi
  elif [ -n "${CLAUDECODE:-}" ]; then echo claude-code
  elif [ -n "${OPENCODE:-}" ]; then echo opencode
  elif [ -n "${COPILOT_CLI:-}" ]; then echo copilot-cli
  else echo unknown
  fi
}

list_json() { # every `gh issue list` goes through here, so the page size is one knob
  local out n
  out=$(gh issue list --limit "$MAX_ISSUES" "$@") || return 1
  n=$(printf '%s' "$out" | jq 'length' 2>/dev/null || printf '0')
  if [ "${n:-0}" -ge "$MAX_ISSUES" ]; then
    warn "hit the page limit ($MAX_ISSUES); results are incomplete. Raise QUEUE_MAX_ISSUES."
  fi
  printf '%s' "$out"
}

ensure_labels() {
  local n color desc block
  for block in "$VOCAB" "$STATE_VOCAB"; do
    while IFS='|' read -r n color desc; do
      [ -n "$n" ] || continue
      if [ "$DRY" = 1 ]; then printf 'would: gh label create %s\n' "$n" >&2; continue; fi
      gh label create "$n" --color "$color" --description "$desc" --force >/dev/null 2>&1 \
        || envfail "could not create or update label '$n'"
    done <<< "$block"
  done
}

labels_of() { # $1 issue -> space-separated label names
  gh issue view "$1" --json labels --jq '[.labels[].name] | join(" ")'
}

add_label() { # $1 issue, $2 label
  local n="$1" l="$2" cur
  ghm issue edit "$n" --add-label "$l" >/dev/null || drift "gh refused to add '$l' to #$n"
  [ "$DRY" = 1 ] && return 0
  cur=$(labels_of "$n") || die "cannot read labels of #$n"
  has_label "$cur" "$l" || drift "'$l' did not land on #$n"
}

remove_label() { # $1 issue, $2 label
  local n="$1" l="$2" cur
  cur=$(labels_of "$n") || die "cannot read labels of #$n"
  has_label "$cur" "$l" || return 0
  ghm issue edit "$n" --remove-label "$l" >/dev/null || drift "gh refused to remove '$l' from #$n"
  [ "$DRY" = 1 ] && return 0
  cur=$(labels_of "$n") || die "cannot read labels of #$n"
  has_label "$cur" "$l" && drift "'$l' is still on #$n"
  return 0
}

clear_assignees() { # the assignee is the claim token; a move ends the claim
  local n="$1" who
  for who in $(gh issue view "$n" --json assignees --jq '.assignees[].login'); do
    ghm issue edit "$n" --remove-assignee "$who" >/dev/null \
      || drift "could not release #$n from $who"
  done
}

apply_queue_label() { # $1 issue, $2 target queue label
  local n="$1" target="$2" q cur
  ensure_labels
  add_label "$n" "$target"
  [ "$DRY" = 1 ] && { say "#$n → $target (dry run)"; return 0; }
  cur=$(labels_of "$n")
  while read -r q; do
    [ "$q" = "$target" ] && continue
    has_label "$cur" "$q" && remove_label "$n" "$q"
  done < <(vocab_names | grep -E '^(agent|human):' || true)
  say "#$n → $target"
}

# ---------------------------------------------------------------- artefacts

frontmatter_field() { # $1 file, $2 key -> value or empty
  awk -v k="$2" '
    NR==1 && $0!="---" { exit }
    NR==1 { infm=1; next }
    infm && $0=="---" { exit }
    infm {
      i=index($0,":")
      if (i>0 && substr($0,1,i-1)==k) {
        v=substr($0,i+1); gsub(/^[ \t]+|[ \t]+$/,"",v); print v; exit
      }
    }' "$1"
}

spec_index() { # issue <TAB> path <TAB> status, for every spec file
  local f issue status
  for f in "$SPECS_DIR"/*.md; do
    [ -f "$f" ] || continue
    issue=$(frontmatter_field "$f" issue)
    [ -n "$issue" ] && [ "$issue" != 0 ] || continue
    status=$(frontmatter_field "$f" status)
    printf '%s\t%s\t%s\n' "$issue" "$f" "${status:-unknown}"
  done
}

plan_index() { # issue <TAB> plan directory, for every sealed-or-not plan index
  local f issue
  for f in "$PLANS_DIR"/*/"$PLAN_INDEX"; do
    [ -f "$f" ] || continue
    issue=$(frontmatter_field "$f" issue)
    [ -n "$issue" ] && [ "$issue" != 0 ] || continue
    printf '%s\t%s\n' "$issue" "$(dirname "$f")"
  done
}

body_without_frontmatter() { # $1 file -> every line after the frontmatter block
  awk 'NR==1 && $0=="---" { fm=1; next } fm && $0=="---" { fm=0; next } !fm' "$1"
}

promote_file() { # $1 inbox file, $2 issue number
  local f="$1" n="$2"
  awk -v n="$n" '
    NR==1 && $0=="---" { print; print "status: promoted"; print "issue: " n; next }
    $0 ~ /^status:/ { next }
    $0 ~ /^issue:/  { next }
    { print }
  ' "$f" > "$f.tmp" || die "could not rewrite $f"
  mv "$f.tmp" "$f"
}

spec_path_for() { spec_index | awk -F'\t' -v n="$1" '$1==n && !seen {print $2; seen=1}'; }
plan_dir_for()  { plan_index | awk -F'\t' -v n="$1" '$1==n && !seen {print $2; seen=1}'; }

gate_failed() { # $1 spec file -> 0 when the file records a gate miss
  case "$(frontmatter_field "$1" gate)" in failed*) return 0 ;; esac
  return 1
}

slug_of() { # $1 issue title -> filename slug
  printf '%s' "$1" |
    sed -E 's/^(bug|idea|scope|spec|intent):[[:space:]]*//' |
    tr '[:upper:]' '[:lower:]' |
    sed -E 's/[^a-z0-9]+/-/g; s/^-+//; s/-+$//'
}

record_rejection() { # $1 issue, $2 slug, $3 note
  local n="$1" slug="$2" note="$3" f
  f=".ai/out-of-scope/$slug.md"
  if [ "$DRY" = 1 ]; then say "would: write $f"; return 0; fi
  mkdir -p .ai/out-of-scope || die "could not create .ai/out-of-scope"
  if [ ! -f "$f" ]; then
    printf '# %s\n\n## Decision\nRejected on %s, from #%s. %s\n\n## Issues\n' \
      "$slug" "$(date +%F)" "$n" "$note" > "$f" || die "could not write $f"
  fi
  printf -- '- #%s: %s, %s\n' "$n" "$(date +%F)" "$note" >> "$f" || die "could not append to $f"
  say "recorded in $f"
}

# ---------------------------------------------------------------- gates

gate_kind() { # $1 issue -> every rung needs a recorded kind
  local n="$1"
  [ -n "$(kind_in "$(labels_of "$n")")" ] \
    || die "#$n has no kind label. Record what the work is first: queue.sh kind --issue $n --to kind:bug"
  return 0
}

gate_scope() { # -> agent:spec
  local n="$1" body tri existing status
  body=$(gh issue view "$n" --json body --jq '.body') || die "cannot read #$n"
  if ! grep -qiE '^#+ *(Outcome|Boundary)' <<< "$body"; then
    tri=$(gh issue view "$n" --json comments \
      --jq "[.comments[].body | select(startswith(\"$TRIAGE_MARK\"))] | length")
    [ "${tri:-0}" -gt 0 ] || die "#$n has neither Outcome/Boundary headings nor a triage marker; nothing to write a spec from"
  fi
  existing=$(spec_path_for "$n")
  if [ -n "$existing" ]; then
    status=$(frontmatter_field "$existing" status)
    [ "$status" = ready ] \
      && die "#$n already has a ready spec at $existing; move it to agent:plan instead"
    say "#$n returns to agent:spec to finish the draft at $existing (status: ${status:-missing})"
  fi
  return 0
}

gate_spec() { # $1 spec file, $2 issue -> agent:plan
  local f="$1" n="$2" topic status marker owned
  [ -n "$f" ] || die '--spec FILE is required to move to agent:plan'
  [ -f "$f" ] || die "no such spec file: $f"
  grep -qiE '^#+ *Problem Statement' "$f" || die "spec has no '## Problem Statement': $f"
  topic=$(frontmatter_field "$f" topic)
  status=$(frontmatter_field "$f" status)
  [ -n "$topic" ] || die "spec frontmatter has no 'topic': $f"
  [ "$status" = ready ] || die "spec status is '${status:-missing}', not 'ready': $f"
  gate_failed "$f" \
    && die "spec records 'gate: $(frontmatter_field "$f" gate)'; answer that line and re-run the gate, or keep status: needs-triage and park it: $f"
  owned=$(frontmatter_field "$f" issue)
  if [ -n "$owned" ] && [ "$owned" != "$n" ]; then
    [ "$owned" = 0 ] \
      && die "spec frontmatter still says 'issue: 0'; write 'issue: $n', then re-run"
    die "spec is owned by issue $owned, not #$n"
  fi
  marker=$(gh issue view "$n" --json comments \
    --jq "[.comments[].body | select(startswith(\"$SPEC_MARK\"))] | length")
  [ "${marker:-0}" -gt 0 ] || die "#$n carries no '$SPEC_MARK' marker comment; publish the spec first"
  return 0
}

gate_plan() { # $1 <plan dir>/<index>, $2 issue -> agent:build
  local f="$1" dir owned
  [ -n "$f" ] || die '--plan PATH is required to move to agent:build'
  case "$f" in */"$PLAN_INDEX") ;; *) die "--plan must be <plan dir>/$PLAN_INDEX, got: $f" ;; esac
  [ -f "$f" ] || die "no such plan file: $f"
  dir=$(dirname "$f")
  [ -f "$dir/$SEAL_FILE" ] || die "no $SEAL_FILE in $dir; seal the plan before it can be built"
  ( cd "$dir" && sha256sum -c "$SEAL_FILE" >/dev/null 2>&1 ) \
    || die "seal does not verify in $dir; re-seal before it can be built"
  owned=$(frontmatter_field "$f" issue)
  if [ -z "$owned" ]; then
    warn "plan has no 'issue:' frontmatter; verify will not be able to trace it"
  elif [ "$owned" != "$2" ]; then
    die "plan is owned by issue $owned, not #$2"
  fi
  return 0
}

# ---------------------------------------------------------------- commands

cmd_init() {
  need_gh
  ensure_labels
  say "vocabulary ready: $(vocab_names | tr '\n' ' ')"
}

cmd_list() {
  local stage='' json=0
  while [ $# -gt 0 ]; do
    case "$1" in
      --stage) stage="${2:-}"; shift 2 || shift ;;
      --json)  json=1; shift ;;
      *) die "unknown option: $1" ;;
    esac
  done
  [ -n "$stage" ] || die 'usage: queue.sh list --stage <label>'
  is_queue "$stage" || die "'$stage' is not a queue label"
  need_gh
  list_json --state open --json number,title,body,labels,assignees \
    | jq -r --arg s "$stage" --argjson j "$json" '
        (map(.number)) as $open
        | .[]
        | select([.labels[].name] | index($s))
        | . as $i
        | ([ $i.body | split("\n")
             | reduce .[] as $l ({in:false, out:[]};
                 if   ($l | test("^#+ *(Depends on|Blocked by)"; "i")) then .in = true
                 elif ($l | test("^#+")) then .in = false
                 elif .in then .out += [ $l | scan("#[0-9]+") | .[1:] | tonumber ]
                 else . end)
             | .out ] | add // []) as $deps
        | select(([ $deps[] | select($open | index(.)) ] | length) == 0)
        | if $j == 1
          then {number, title, assignees: [.assignees[].login], blocked_by: $deps}
               | tojson
          else "\(.number)\t\(.title)\t\([.assignees[].login] | join(","))"
          end'
}

cmd_claim() {
  local stage='' want='' target me cur newest art next harness session body first
  while [ $# -gt 0 ]; do
    case "$1" in
      --stage) stage="${2:-}"; shift 2 || shift ;;
      --issue) want="${2:-}";  shift 2 || shift ;;
      --harness) harness="${2:-}"; shift 2 || shift ;;
      --session) session="${2:-}"; shift 2 || shift ;;
      *) die "unknown option: $1" ;;
    esac
  done
  [ -n "$stage" ] || die 'usage: queue.sh claim --stage <label> [--issue N] [--harness NAME] [--session NAME]'
  is_queue "$stage" || die "'$stage' is not a queue label"
  need_gh
  ensure_labels
  me=$(gh api user --jq '.login' 2>/dev/null) || envfail "cannot determine the logged-in account"
  [ -n "${harness:-}" ] || harness=$(detect_harness)
  if [ -z "${session:-}" ] && [ -n "${PI_SESSION_ID:-}" ]; then
    session="$PI_SESSION_ID"
  fi
  # The first line is the only content the race check parses. `work` is the rung
  # with its prefix removed, so it cannot drift from the label on the issue.
  body="claim: $me

- work: ${stage#*:}
- harness: $harness"
  if [ -n "${session:-}" ]; then
    body="$body
- session: $session"
  fi
  body="$body
- started: $(date -u +%Y-%m-%dT%H:%M:%SZ)
- host: $(hostname -s 2>/dev/null || echo host)"

  if [ -n "$want" ]; then
    target="$want"
    cur=$(labels_of "$target") || die "cannot read #$target"
    has_label "$cur" "$stage" || die "#$target is not at $stage"
  else
    target=$(cmd_list --stage "$stage" | awk -F'\t' '$3=="" && !seen {print $1; seen=1}')
  fi
  [ -n "${target:-}" ] || { say "nothing claimable at $stage"; return 0; }

  ghm issue edit "$target" --add-assignee @me >/dev/null || drift "could not assign #$target"
  ghm issue comment "$target" \
    --body "$body" >/dev/null \
    || drift "could not post the claim comment on #$target"

  if [ "$DRY" = 1 ]; then say "would claim #$target"; return 0; fi

  newest=$(gh issue view "$target" --json comments \
    --jq '[.comments[].body | select(startswith("claim:"))] | last // ""')
  first=$(printf '%s\n' "$newest" | head -1)
  case "$first" in
    "claim: $me") ;;
    "claim: $me "*) ;;
    *)
      gh issue edit "$target" --remove-assignee @me >/dev/null 2>&1 || true
      die "lost the claim on #$target to: ${newest:-another runner}"
      ;;
  esac

  case "$stage" in
    agent:spec)  art=$(spec_path_for "$target")
                 if [ -z "$art" ]; then
                   art="issue #$target (no spec file yet)"
                 else
                   local s g
                   s=$(frontmatter_field "$art" status)
                   g=$(frontmatter_field "$art" gate)
                   art="spec $art (status: ${s:-missing}${g:+, gate: $g})"
                 fi
                 next="grill-to-spec (ask the human to run /skill:grill-to-spec) or spec-from-issue";;
    agent:plan)  art=$(spec_path_for "$target");  next="writing-plans" ;;
    agent:build) art=$(plan_dir_for "$target");   next="executing-plans" ;;
    *)           art="issue #$target";            next="triage" ;;
  esac
  say "claimed #$target"
  say "artefact: ${art:-none found — see queue.sh verify}"
  say "next:     $next"
}

cmd_move() {
  local n='' to='' spec='' plan='' reason=''
  while [ $# -gt 0 ]; do
    case "$1" in
      --issue)  n="${2:-}";      shift 2 || shift ;;
      --to)     to="${2:-}";     shift 2 || shift ;;
      --spec)   spec="${2:-}";   shift 2 || shift ;;
      --plan)   plan="${2:-}";   shift 2 || shift ;;
      --reason) reason="${2:-}"; shift 2 || shift ;;
      *) die "unknown option: $1" ;;
    esac
  done
  [ -n "$n" ] && [ -n "$to" ] || die 'usage: queue.sh move --issue N --to <label>'
  is_vocab "$to" || die "'$to' is not in the vocabulary (see: queue.sh init --help)"
  need_gh

  # One precondition for every rung, separate from the evidence each rung demands.
  case "$to" in agent:*) gate_kind "$n" ;; esac

  case "$to" in
    agent:spec)  gate_scope "$n" ;;
    agent:plan)  gate_spec "$spec" "$n" ;;
    agent:build) gate_plan "$plan" "$n" ;;
    human:*)     [ -n "$reason" ] || die "--reason is required to move to $to" ;;
    kind:intent) ;;
  esac

  if is_queue "$to"; then
    apply_queue_label "$n" "$to"
    clear_assignees "$n"
    [ -n "$reason" ] && ghm issue comment "$n" --body "Moved to $to: $reason" >/dev/null || true
  else
    ensure_labels
    add_label "$n" "$to"
    say "#$n → $to"
  fi
  return 0
}

cmd_kind() {
  local n='' to='' cur q
  while [ $# -gt 0 ]; do
    case "$1" in
      --issue) n="${2:-}"; shift 2 || shift ;;
      --to)    to="${2:-}";  shift 2 || shift ;;
      *) die "unknown option: $1" ;;
    esac
  done
  [ -n "$n" ] || die '--issue N is required'
  is_item_kind "$to" || die "--to must be one of: $ITEM_KINDS"
  need_gh
  ensure_labels
  cur=$(labels_of "$n") || die "cannot read #$n"
  # The axis holds one value, so the previous answer is removed rather than stacked.
  for q in $ITEM_KINDS; do
    [ "$q" = "$to" ] && continue
    has_label "$cur" "$q" && remove_label "$n" "$q"
  done
  add_label "$n" "$to"
  say "#$n kind: ${to#kind:}"
}

cmd_park() {
  local n='' to='' reason=''
  while [ $# -gt 0 ]; do
    case "$1" in
      --issue)  n="${2:-}";      shift 2 || shift ;;
      --to)     to="${2:-}";     shift 2 || shift ;;
      --reason) reason="${2:-}"; shift 2 || shift ;;
      *) die "unknown option: $1" ;;
    esac
  done
  [ -n "$n" ] || die '--issue N is required'
  case "$to" in human:triage|human:info) ;; *) die "--to must be human:triage or human:info" ;; esac
  [ -n "$reason" ] || die '--reason TEXT is required'
  need_gh
  ghm issue comment "$n" --body "Parked at $to: $reason" >/dev/null || drift "could not comment on #$n"
  apply_queue_label "$n" "$to"
  clear_assignees "$n"
}

cmd_close() {
  local n='' reason='' note='' of='' concept='' state folded slug body
  while [ $# -gt 0 ]; do
    case "$1" in
      --issue)  n="${2:-}";      shift 2 || shift ;;
      --reason) reason="${2:-}"; shift 2 || shift ;;
      --note)   note="${2:-}";   shift 2 || shift ;;
      --of)     of="${2:-}";     shift 2 || shift ;;
      --concept) concept="${2:-}"; shift 2 || shift ;;
      *) die "unknown option: $1" ;;
    esac
  done
  [ -n "$n" ] || die '--issue N is required'
  case "$reason" in
    done)     state=completed ;;
    wontfix)  state='not planned' ;;
    dup)      state=duplicate ;;
    deferred) state='not planned' ;;
    *) die '--reason must be done, wontfix, dup or deferred' ;;
  esac
  need_gh
  folded="$reason"
  if [ "$reason" = dup ] && [ -n "$of" ]; then
    folded="dup of #$of"
  elif [ -n "$note" ]; then
    folded="$reason: $note"
  fi
  body="Closing: $folded"
  if [ "$reason" = wontfix ]; then
    slug="$concept"
    [ -n "$slug" ] || slug=$(slug_of "$(gh issue view "$n" --json title --jq '.title')")
    [ -n "$slug" ] || die "could not derive a concept name for #$n, pass --concept SLUG"
    record_rejection "$n" "$slug" "${note:-no reason given}"
    body="$body
- recorded in .ai/out-of-scope/$slug.md"
  fi
  ghm issue comment "$n" --body "$body" >/dev/null || drift "could not comment on #$n"
  ghm issue close "$n" --reason "$state" >/dev/null || drift "could not close #$n"
  clear_assignees "$n"
  local q cur
  cur=$(labels_of "$n") || die "cannot read #$n"
  while read -r q; do
    has_label "$cur" "$q" && remove_label "$n" "$q"
  done < <(vocab_names | grep -E '^(agent|human):' || true)
  if [ "$reason" = deferred ]; then
    ensure_labels
    add_label "$n" deferred
  else
    remove_label "$n" deferred
  fi
  say "#$n closed ($reason)"
}

cmd_icebox() {  need_gh
  list_json --state closed --label deferred --json number,title |
    jq -r '.[] | "#\(.number)\t\(.title)"'
}

cmd_promote() {
  local f='' title='' url='' num='' tmp='' kind=''
  while [ $# -gt 0 ]; do
    case "$1" in
      --file) f="${2:-}"; shift 2 || shift ;;
      *) die "unknown option: $1" ;;
    esac
  done
  [ -n "$f" ] || die 'usage: queue.sh promote --file <inbox file>'
  [ -f "$f" ] || die "no such file: $f"
  [ -n "$(frontmatter_field "$f" captured)" ] || die "$f has no 'captured:' frontmatter, so it is not a capture"
  [ -z "$(frontmatter_field "$f" issue)" ] || die "$f is already promoted, its frontmatter names an issue"
  title=$(frontmatter_field "$f" title)
  [ -n "$title" ] || die "$f has no 'title:' frontmatter"
  # Checked before the issue exists, so a bad value leaves no half-made issue behind.
  kind=$(frontmatter_field "$f" kind)
  [ -z "$kind" ] || is_item_kind "kind:$kind" || die "$f records 'kind: $kind', which is not one of: ${ITEM_KINDS//kind:/}"
  need_gh
  if [ "$DRY" = 1 ]; then
    say "would: gh issue create --title $title --body-file $f"
    say "would: park the new issue at human:triage and write issue: into $f"
    [ -z "$kind" ] || say "would: record kind: $kind on the new issue"
    return 0
  fi
  tmp=$(mktemp)
  body_without_frontmatter "$f" > "$tmp"
  url=$(gh issue create --title "$title" --body-file "$tmp" 2>/dev/null) || url=''
  rm -f "$tmp"
  [ -n "$url" ] || die "could not create an issue from $f"
  num="${url##*/}"
  case "$num" in ''|*[!0-9]*) die "could not read an issue number from: $url" ;; esac
  apply_queue_label "$num" human:triage
  [ -z "$kind" ] || add_label "$num" "kind:$kind"
  promote_file "$f" "$num"
  say "#$num promoted from $f"
}

cmd_reopen() {
  local n='' reason=''
  while [ $# -gt 0 ]; do
    case "$1" in
      --issue)  n="${2:-}";      shift 2 || shift ;;
      --reason) reason="${2:-}"; shift 2 || shift ;;
      *) die "unknown option: $1" ;;
    esac
  done
  [ -n "$n" ] || die '--issue N is required'
  [ -n "$reason" ] || die '--reason TEXT is required'
  need_gh
  ghm issue reopen "$n" >/dev/null || drift "could not reopen #$n"
  remove_label "$n" deferred
  apply_queue_label "$n" human:triage
  ghm issue comment "$n" --body "Reopened: $reason" >/dev/null || drift "could not comment on #$n"
  clear_assignees "$n"
}

cmd_verify() {
  local json=0 findings=0
  while [ $# -gt 0 ]; do
    case "$1" in
      --json) json=1; shift ;;
      *) die "unknown option: $1" ;;
    esac
  done
  need_gh

  addf() { # $1 rule, $2 issue, $3 detail
    findings=$((findings + 1))
    if [ "$json" = 1 ]; then
      printf '{"rule":"%s","issue":"%s","detail":"%s"}\n' "$1" "$2" "$3"
    else
      printf '%s #%s %s\n' "$1" "$2" "$3"
    fi
  }

  local repo_labels n
  repo_labels=$(gh label list --limit 500 --json name --jq '[.[].name] | .[]') || envfail "cannot list labels"
  while read -r n; do
    grep -Fxq "$n" <<< "$repo_labels" || addf V7 '-' "label '$n' is missing from the repo"
  done < <(vocab_names)

  local specs plans
  specs=$(spec_index)
  plans=$(plan_index)

  local num state labels q qcount kindcnt queued
  while IFS=$'\t' read -r num state labels; do
    qcount=0; kindcnt=0; queued=0
    for q in $labels; do
      is_queue "$q" && qcount=$((qcount + 1))
      case "$q" in kind:*) kindcnt=$((kindcnt + 1)) ;; esac
      case "$q" in agent:*) queued=1 ;; esac
    done
    if [ "$state" = OPEN ]; then
      if has_label "$labels" kind:intent; then
        [ "$qcount" -eq 0 ] || addf V1 "$num" "epic carries a queue label ($labels)"
      else
        [ "$qcount" -eq 1 ] || addf V1 "$num" "open with $qcount queue labels ($labels)"
      fi
    else
      [ "$qcount" -eq 0 ] || addf V2 "$num" "closed but still queued ($labels)"
    fi
    [ "$kindcnt" -le 1 ] || addf V6 "$num" "$kindcnt kind labels ($labels)"

    # Queued work needs a kind. A parked item waits for a human to decide what it is,
    # and an epic is a container rather than a queue item.
    if [ "$state" = OPEN ] && [ "$queued" = 1 ] && ! has_label "$labels" kind:intent; then
      [ -n "$(kind_in "$labels")" ] || addf V12 "$num" 'queued with no kind label'
    fi

    for q in $labels; do
      is_vocab "$q" && continue
      is_allowed "$q" || addf V8 "$num" "label '$q' is outside the vocabulary"
    done

    if [ "$state" = OPEN ] && has_label "$labels" agent:plan; then
      [ -n "$(spec_path_for "$num")" ] || addf V3 "$num" "agent:plan but no spec file names issue $num"
    fi
    if [ "$state" = OPEN ] && has_label "$labels" agent:build; then
      local pdir; pdir=$(plan_dir_for "$num")
      if [ -z "$pdir" ]; then
        addf V4 "$num" "agent:build but no plan directory names issue $num"
      elif [ ! -f "$pdir/$SEAL_FILE" ] || ! ( cd "$pdir" && sha256sum -c "$SEAL_FILE" >/dev/null 2>&1 ); then
        addf V4 "$num" "agent:build but the seal does not verify in $pdir"
      fi
    fi
    if [ "$state" = OPEN ] && has_label "$labels" agent:spec; then
      local body tri
      body=$(gh issue view "$num" --json body --jq '.body')
      if ! grep -qiE '^#+ *(Outcome|Boundary)' <<< "$body"; then
        tri=$(gh issue view "$num" --json comments \
          --jq "[.comments[].body | select(startswith(\"$TRIAGE_MARK\"))] | length")
        [ "${tri:-0}" -gt 0 ] || addf V9 "$num" "agent:spec but no Outcome/Boundary and no triage marker"
      fi
    fi
  done < <(list_json --state all --json number,state,labels \
             | jq -r '.[] | "\(.number)\t\(.state)\t\([.labels[].name] | join(" "))"')

  local sissue spath sstatus at_plan at_build open_set
  open_set=$(list_json --state open --json number | jq -r '.[].number') || open_set=''
  at_plan=$(list_json --label agent:plan --state open --json number | jq -r '.[].number') || at_plan=''
  at_build=$(list_json --label agent:build --state open --json number | jq -r '.[].number') || at_build=''
  while IFS=$'\t' read -r sissue spath sstatus; do
    [ -n "$sissue" ] || continue
    [ "$sstatus" = ready ] || continue
    grep -Fxq "$sissue" <<< "$open_set" || continue
    grep -Fxq "$sissue" <<< "$at_plan"$'\n'"$at_build" \
      || addf V5 "$sissue" "spec $spath is ready but the issue is at neither agent:plan nor agent:build"
  done <<< "$specs"
  while IFS=$'\t' read -r sissue spath sstatus; do
    [ -n "$sissue" ] || continue
    [ "$sstatus" = ready ] || continue
    grep -Fxq "$sissue" <<< "$open_set" || continue
    if gate_failed "$spath"; then
      addf V11 "$sissue" "spec says status: ready but records 'gate: $(frontmatter_field "$spath" gate)': $spath"
    fi
  done <<< "$specs"

  local f
  for f in "$INBOX_DIR"/*.md; do
    [ -f "$f" ] || continue
    [ -n "$(frontmatter_field "$f" issue)" ] && continue
    addf V10 '-' "captured but not promoted: $f"
  done

  if [ "$findings" -eq 0 ]; then
    [ "$json" = 1 ] || say 'clean: no drift'
    return 0
  fi
  [ "$json" = 1 ] || printf '\n%d finding(s). Run: queue.sh reconcile\n' "$findings"
  exit 3
}

cmd_reconcile() {
  local n labels state q qcount kindcnt target
  need_gh
  ensure_labels

  while IFS=$'\t' read -r n state labels; do
    qcount=0; kindcnt=0
    for q in $labels; do
      is_queue "$q" && qcount=$((qcount + 1))
      case "$q" in kind:*) kindcnt=$((kindcnt + 1)) ;; esac
    done

    if [ "$state" != OPEN ]; then
      if [ "$qcount" -gt 0 ]; then
        for q in $labels; do is_queue "$q" && remove_label "$n" "$q"; done
        say "#$n closed: queue label removed"
      fi
      continue
    fi

    if has_label "$labels" kind:intent; then
      if [ "$qcount" -gt 0 ]; then
        for q in $labels; do is_queue "$q" && remove_label "$n" "$q"; done
        say "#$n epic: queue label removed"
      fi
    elif [ "$qcount" -eq 0 ]; then
      ghm issue comment "$n" --body "Reconciled: no queue label found. Routed to human:triage." >/dev/null || true
      apply_queue_label "$n" human:triage
    elif [ "$qcount" -gt 1 ]; then
      ghm issue comment "$n" --body "Reconciled: $qcount queue labels ($labels). A human decides which one is true." >/dev/null || true
      apply_queue_label "$n" human:triage
    elif has_label "$labels" agent:plan && [ -z "$(spec_path_for "$n")" ]; then
      ghm issue comment "$n" --body "Reconciled: agent:plan but no spec file names issue $n." >/dev/null || true
      apply_queue_label "$n" human:triage
    elif has_label "$labels" agent:spec; then
      local sbody stri
      sbody=$(gh issue view "$n" --json body --jq '.body')
      if ! grep -qiE '^#+ *(Outcome|Boundary)' <<< "$sbody"; then
        stri=$(gh issue view "$n" --json comments \
          --jq "[.comments[].body | select(startswith(\"$TRIAGE_MARK\"))] | length")
        if [ "${stri:-0}" -eq 0 ]; then
          ghm issue comment "$n" \
            --body "Reconciled: agent:spec but no Outcome/Boundary section and no triage marker." >/dev/null || true
          apply_queue_label "$n" human:triage
        fi
      fi
    elif has_label "$labels" agent:build; then
      local pdir; pdir=$(plan_dir_for "$n")
      if [ -z "$pdir" ] || [ ! -f "$pdir/$SEAL_FILE" ] \
         || ! ( cd "$pdir" && sha256sum -c "$SEAL_FILE" >/dev/null 2>&1 ); then
        ghm issue comment "$n" --body "Reconciled: agent:build but no verified plan for issue $n." >/dev/null || true
        apply_queue_label "$n" human:triage
      fi
    fi

    if [ "$kindcnt" -gt 1 ]; then
      for q in $labels; do
        case "$q" in
          kind:intent) ;;
          kind:*) remove_label "$n" "$q" ;;
        esac
      done
      say "#$n: extra kind label removed"
    fi
  done < <(list_json --state all --json number,state,labels \
             | jq -r '.[] | "\(.number)\t\(.state)\t\([.labels[].name] | join(" "))"')

  local sissue spath sstatus at_plan at_build open_set
  open_set=$(list_json --state open --json number | jq -r '.[].number') || open_set=''
  at_plan=$(list_json --label agent:plan --state open --json number | jq -r '.[].number') || at_plan=''
  at_build=$(list_json --label agent:build --state open --json number | jq -r '.[].number') || at_build=''
  while IFS=$'\t' read -r sissue spath sstatus; do
    [ -n "$sissue" ] || continue
    [ "$sstatus" = ready ] || continue
    grep -Fxq "$sissue" <<< "$open_set" || continue
    grep -Fxq "$sissue" <<< "$at_plan"$'\n'"$at_build" && continue
    if gate_failed "$spath"; then
      say "#$sissue: spec records a failed gate, leaving it where it is ($spath)"
      continue
    fi
    say "#$sissue: spec is ready, moving it to agent:plan"
    apply_queue_label "$sissue" agent:plan
  done <<< "$(spec_index)"

  say 'reconcile done'
}

cmd_triage() {
  local n=''
  while [ $# -gt 0 ]; do
    case "$1" in
      --issue) n="${2:-}"; shift 2 || shift ;;
      *) die "unknown option: $1" ;;
    esac
  done
  [ -n "$n" ] || die 'usage: queue.sh triage --issue N'
  need_gh
  local body labels tri spec plan
  body=$(gh issue view "$n" --json body --jq '.body') || die "cannot read #$n"
  labels=$(labels_of "$n")
  tri=$(gh issue view "$n" --json comments \
    --jq "[.comments[].body | select(startswith(\"$TRIAGE_MARK\"))] | last // \"\"")
  spec=$(spec_path_for "$n"); plan=$(plan_dir_for "$n")
  say "#$n labels: ${labels:-none}"
  say "body headings: $(printf '%s' "$body" | grep -oiE '^#+ *[A-Za-z ]+' | sed 's/^#* *//' | paste -sd, - || true)"
  say "outcome/boundary: $(grep -qiE '^#+ *(Outcome|Boundary)' <<< "$body" && echo yes || echo no)"
  say "spec: ${spec:-none}"
  say "plan: ${plan:-none}"
  say "last triage marker: ${tri:-none}"
  say 'exits: agent:spec | agent:plan | human:info | close'
  say 'this command decides nothing; the skill does.'
}

cmd_migrate() {
  local map=''
  while [ $# -gt 0 ]; do
    case "$1" in
      --map) map="${2:-}"; shift 2 || shift ;;
      *) die "unknown option: $1" ;;
    esac
  done
  [ -n "$map" ] || die 'usage: queue.sh migrate --map FILE   (lines: old->new, or old->- to drop)'
  [ -f "$map" ] || die "no such map file: $map"
  need_gh
  ensure_labels
  local line old new nums n
  while IFS= read -r line; do
    line="${line%%#*}"
    line="${line#"${line%%[![:space:]]*}"}"
    line="${line%"${line##*[![:space:]]}"}"
    [ -n "$line" ] || continue
    case "$line" in *'->'*) ;; *) die "map line needs old->new: $line" ;; esac
    old="${line%%->*}"; new="${line#*->}"
    old="${old%"${old##*[![:space:]]}"}"; new="${new#"${new%%[![:space:]]*}"}"
    [ -n "$old" ] || continue
    nums=$(list_json --label "$old" --state all --json number | jq -r '.[].number') || continue
    for n in $nums; do
      if [ "$new" != '-' ]; then
        ghm issue edit "$n" --add-label "$new" >/dev/null || warn "could not add $new to #$n"
      fi
      ghm issue edit "$n" --remove-label "$old" >/dev/null || warn "could not remove $old from #$n"
      say "#$n: $old → ${new}"
    done
    ghm label delete "$old" --yes >/dev/null 2>&1 || true
    if [ "$DRY" = 1 ]; then
      say "label '$old' would be deleted"
    elif grep -Fxq "$old" <<< "$(gh label list --limit 500 --json name --jq '.[].name')"; then
      warn "could not delete label '$old'"
    else
      say "label '$old' gone"
    fi
  done < "$map"
  say 'migrate done. Next: queue.sh verify'
}

# ---------------------------------------------------------------- main

usage() {
  awk 'NR>1 && /^#/ { sub(/^# ?/, ""); print; next } NR>1 { exit }' "$0"
}

case "${1:-}" in
  -h|--help|help|'') usage; exit 0 ;;
esac
sub="$1"; shift

# --dry-run is accepted anywhere in the argument list.
parsed=()
for a in "$@"; do
  if [ "$a" = '--dry-run' ]; then DRY=1; else parsed+=("$a"); fi
done
if [ ${#parsed[@]} -gt 0 ]; then set -- "${parsed[@]}"; else set --; fi

case "$sub" in
  init)      cmd_init "$@" ;;
  list)      cmd_list "$@" ;;
  claim)     cmd_claim "$@" ;;
  icebox)    cmd_icebox "$@" ;;
  move)      cmd_move "$@" ;;
  park)      cmd_park "$@" ;;
  kind)      cmd_kind "$@" ;;
  promote)   cmd_promote "$@" ;;
  close)     cmd_close "$@" ;;
  reopen)    cmd_reopen "$@" ;;
  verify)    cmd_verify "$@" ;;
  reconcile) cmd_reconcile "$@" ;;
  triage)    cmd_triage "$@" ;;
  migrate)   cmd_migrate "$@" ;;
  *) die "unknown command: $sub" ;;
esac
