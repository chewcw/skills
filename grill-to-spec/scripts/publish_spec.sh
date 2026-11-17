#!/usr/bin/env bash
# Publish a grill-to-spec spec to a GitHub issue, or read it back.
#
#   publish_spec.sh search  "KEYWORDS"        # open issues matching the topic
#   publish_spec.sh publish --spec FILE --topic TOPIC --gate pass|fail \
#                           (--issue N | --new) [--dry-run]
#   publish_spec.sh recover --issue N         # newest spec comment, else body
#   publish_spec.sh close-loop --issue N --plan PATH
#   publish_spec.sh scan [--fix]              # ready-for-agent issues already planned
#
# publish: strips YAML frontmatter from FILE, then comments the spec on an
# existing issue behind a `<!-- spec: TOPIC -->` marker (issue body untouched)
# or creates a new issue, and sets labels from the readiness gate.
# recover: prints the newest marked spec comment, else the issue body.
# close-loop: comments the plan path and swaps ready-for-agent -> planned.
# scan: finds issues still labeled ready-for-agent that already carry a Plan:
# comment, i.e. planned twice. --fix moves their label to planned.
#
# Run from the target repo, or set GH_REPO=owner/name.
# Exit: 0 ok, 1 bad usage or missing input, 2 gh missing/not authenticated.
set -euo pipefail

LIMIT=65536
tmp_body=''
tmp_marker=''
cleanup() { rm -f "${tmp_body:-}" "${tmp_marker:-}"; }
trap cleanup EXIT
MARKER_PREFIX='<!-- spec:'

die() { printf 'error: %s\n' "$*" >&2; exit 1; }
warn() { printf 'warn: %s\n' "$*" >&2; }

need_gh() {
  command -v gh >/dev/null 2>&1 || { warn "gh is not installed. Write the spec file only."; exit 2; }
  gh auth status >/dev/null 2>&1 || { warn "gh is not authenticated. Write the spec file only."; exit 2; }
}

# Spec file minus its leading YAML frontmatter, leading blank lines removed.
strip_frontmatter() {
  awk 'NR==1 && /^---$/ {f=1; next} f && /^---$/ {f=0; next} !f' "$1" | sed '/./,$!d'
}

newest_marked() { # $1 = issue number -> comment body, or empty
  gh issue view "$1" --json comments \
    --jq '[.comments[].body | select(startswith("<!-- spec:"))] | last // ""'
}

ensure_labels() {
  for l in spec ready-for-agent needs-triage planned; do
    gh label create "$l" --force >/dev/null 2>&1 || true
  done
}

set_gate_labels() { # $1 = issue, $2 = pass|fail
  local n="$1" g="$2"
  if [ "$g" = pass ]; then
    gh issue edit "$n" --add-label spec --add-label ready-for-agent \
      --remove-label needs-triage --remove-label ready-to-spec >/dev/null || \
      warn "could not set labels on #$n; set them by hand"
  else
    gh issue edit "$n" --add-label spec --add-label needs-triage \
      --remove-label ready-for-agent >/dev/null || \
      warn "could not set labels on #$n; set them by hand"
  fi
}

cmd_search() {
  need_gh
  [ $# -ge 1 ] || die 'usage: publish_spec.sh search "KEYWORDS"'
  gh issue list --state open --search "in:title,body \"$*\"" \
    --json number,title,labels,url \
    --jq '.[] | "#\(.number) \(.title)  [\(.labels | map(.name) | join(","))]  \(.url)"'
}

cmd_publish() {
  local spec='' topic='' gate='' issue='' new=0 dry=0
  while [ $# -gt 0 ]; do
    case "$1" in
      --spec)  spec="${2:-}";  shift 2 || shift ;;
      --topic) topic="${2:-}"; shift 2 || shift ;;
      --gate)  gate="${2:-}";  shift 2 || shift ;;
      --issue) issue="${2:-}"; shift 2 || shift ;;
      --new)   new=1; shift ;;
      --dry-run) dry=1; shift ;;
      *) die "unknown option: $1" ;;
    esac
  done

  [ -n "$spec" ] || die '--spec FILE is required'
  [ -f "$spec" ] || die "no such spec file: $spec"
  [ -n "$topic" ] || die '--topic TOPIC is required'
  case "$gate" in pass|fail) ;; *) die '--gate must be pass or fail' ;; esac
  [ -n "$issue" ] || [ "$new" = 1 ] || \
    die 'pick a target: --issue N to reuse an issue, or --new to create one'

  tmp_body=$(mktemp)
  strip_frontmatter "$spec" > "$tmp_body"
  [ -s "$tmp_body" ] || die "spec body is empty after stripping frontmatter"

  if [ -n "$issue" ]; then
    tmp_marker=$(mktemp)
    { printf '%s %s -->\n\n' "$MARKER_PREFIX" "$topic"; cat "$tmp_body"; } > "$tmp_marker"
    local size; size=$(wc -c < "$tmp_marker")
    [ "$size" -le "$LIMIT" ] || die "spec is $size bytes; GitHub comments stop at $LIMIT. Handle it by hand: link the file instead of inlining it."

    if [ "$dry" = 1 ]; then
      echo "WOULD comment on #$issue ($size bytes, marker '${MARKER_PREFIX} $topic -->')"
      echo "WOULD set labels: spec, $( [ "$gate" = pass ] && echo ready-for-agent || echo needs-triage )"
      return 0
    fi
    need_gh
    if [ "$(newest_marked "$issue")" = "$(cat "$tmp_marker")" ]; then
      echo "#$issue already carries this spec comment; nothing posted"
    else
      gh issue comment "$issue" --body-file "$tmp_marker" >/dev/null
      echo "#$issue: spec posted as a comment"
    fi
    ensure_labels
    set_gate_labels "$issue" "$gate"
    echo "next: set issue: $issue and spec_in: comment in the spec frontmatter"
    return 0
  fi

  local size; size=$(wc -c < "$tmp_body")
  [ "$size" -le "$LIMIT" ] || die "spec is $size bytes; GitHub issue bodies stop at $LIMIT. Handle it by hand: open the issue with a link to the file."

  if [ "$dry" = 1 ]; then
    echo "WOULD create issue: spec: $topic ($size bytes)"
    echo "WOULD set labels: spec, $( [ "$gate" = pass ] && echo ready-for-agent || echo needs-triage )"
    return 0
  fi
  need_gh
  ensure_labels
  local url
  url=$(gh issue create --title "spec: $topic" --body-file "$tmp_body" \
    --label spec --label "$( [ "$gate" = pass ] && echo ready-for-agent || echo needs-triage )")
  echo "$url"
  echo "next: set issue: <number from the URL> and spec_in: body in the spec frontmatter"
}

cmd_recover() {
  need_gh
  local issue=''
  while [ $# -gt 0 ]; do
    case "$1" in
      --issue) issue="${2:-}"; shift 2 || shift ;;
      *) die "unknown option: $1" ;;
    esac
  done
  [ -n "$issue" ] || die '--issue N is required'
  gh issue view "$issue" --json body,comments \
    --jq '(.comments | map(.body) | map(select(startswith("<!-- spec:"))) | last) // .body' \
    | sed '/^<!-- spec:/d' | sed '/./,$!d'
}

cmd_scan() {
  need_gh
  local fix=0
  while [ $# -gt 0 ]; do
    case "$1" in
      --fix) fix=1; shift ;;
      *) die "unknown option: $1" ;;
    esac
  done

  local stale=0 num plan
  while IFS=$'\t' read -r num plan; do
    [ -n "$num" ] || continue
    stale=$((stale + 1))
    printf '#%s still ready-for-agent but already planned: %s\n' "$num" "$plan"
    if [ "$fix" = 1 ]; then
      if gh issue edit "$num" --remove-label ready-for-agent --add-label planned >/dev/null; then
        printf '  #%s moved to planned\n' "$num"
      else
        warn "could not relabel #$num"
      fi
    fi
  done < <(gh issue list --label ready-for-agent --state open --limit 200 \
    --json number,comments \
    --jq '.[] | .number as $n
          | ([.comments[].body | select(startswith("Plan:"))] | last // "")
          | select(. != "") | "\($n)\t\(.)"')

  if [ "$stale" -eq 0 ]; then
    echo 'no drift: no ready-for-agent issue carries a Plan: comment'
  else
    [ "$fix" = 1 ] || echo 'rerun with --fix to move these to planned'
  fi
}

cmd_close_loop() {
  need_gh
  local issue='' plan=''
  while [ $# -gt 0 ]; do
    case "$1" in
      --issue) issue="${2:-}"; shift 2 || shift ;;
      --plan)  plan="${2:-}";  shift 2 || shift ;;
      *) die "unknown option: $1" ;;
    esac
  done
  [ -n "$issue" ] || die '--issue N is required'
  [ -n "$plan" ] || die '--plan PATH is required'
  gh issue comment "$issue" --body "Plan: $plan" >/dev/null
  gh issue edit "$issue" --remove-label ready-for-agent --add-label planned >/dev/null
  echo "#$issue: plan recorded, label moved to planned"
}

[ $# -ge 1 ] || die 'usage: publish_spec.sh {search|publish|recover|close-loop|scan} ...'
case "$1" in -h|--help|help) sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;; esac
sub="$1"; shift
case "$sub" in
  search)     cmd_search "$@" ;;
  publish)    cmd_publish "$@" ;;
  recover)    cmd_recover "$@" ;;
  close-loop) cmd_close_loop "$@" ;;
  scan)       cmd_scan "$@" ;;
  *) die "unknown command: $sub" ;;
esac
