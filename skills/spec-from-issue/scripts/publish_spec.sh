#!/usr/bin/env bash
# Vendored from grill-to-spec/scripts/publish_spec.sh. Keep both copies in sync.
# This vendored copy keeps spec-from-issue installable on its own.
#
# Publish a spec to a GitHub issue, or read it back. Content only: labels are
# owned by work-queue.
#
#   publish_spec.sh search  "KEYWORDS"        # open issues matching the topic
#   publish_spec.sh publish --spec FILE --topic TOPIC \
#                           (--issue N | --new) [--label L]... [--dry-run]
#   publish_spec.sh recover --issue N         # newest spec comment, else body
#
# publish: strips YAML frontmatter from FILE, then comments the spec on an
# existing issue behind a `<!-- spec: TOPIC -->` marker (issue body untouched)
# or creates a new issue, titled TOPIC. Refuses a spec whose frontmatter records
# `gate: failed`: a failed draft must not wear a marker. Never moves a label: the
# caller then runs `work-queue move --issue N --to agent:plan --spec FILE`, which
# is what applies the rung label, checks the gate and reads the label back.
# `--new` requires exactly one `--label kind:*`, because an issue tagged at
# creation never passes the move gate that would otherwise demand one.
# recover: prints the newest marked spec comment, else the issue body.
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

# The frontmatter's gate verdict: "passed", or "failed — <line>: <what is missing>".
gate_verdict() {
  awk 'NR==1 && $0=="---" {fm=1; next} fm && $0=="---" {exit} fm' "$1" \
    | sed -n 's/^gate:[[:space:]]*//p' | head -1
}

newest_marked() { # $1 = issue number -> comment body, or empty
  gh issue view "$1" --json comments \
    --jq '[.comments[].body | select(startswith("<!-- spec:"))] | last // ""'
}

cmd_search() {
  need_gh
  [ $# -ge 1 ] || die 'usage: publish_spec.sh search "KEYWORDS"'
  gh issue list --state open --search "in:title,body \"$*\"" \
    --json number,title,labels,url \
    --jq '.[] | "#\(.number) \(.title)  [\(.labels | map(.name) | join(","))]  \(.url)"'
}

cmd_publish() {
  local spec='' topic='' issue='' new=0 dry=0 gate_line=''
  local labels=()
  while [ $# -gt 0 ]; do
    case "$1" in
      --spec)  spec="${2:-}";  shift 2 || shift ;;
      --topic) topic="${2:-}"; shift 2 || shift ;;
      --issue) issue="${2:-}"; shift 2 || shift ;;
      --label) labels+=("${2:-}"); shift 2 || shift ;;
      --new)   new=1; shift ;;
      --dry-run) dry=1; shift ;;
      *) die "unknown option: $1" ;;
    esac
  done

  [ -n "$spec" ] || die '--spec FILE is required'
  [ -f "$spec" ] || die "no such spec file: $spec"
  gate_line=$(gate_verdict "$spec")
  case "$gate_line" in
    failed*)
      die "this spec records 'gate: $gate_line'. A failed draft is not published: answer that line and re-run the gate, or keep the file local and park the issue." ;;
  esac
  [ -n "$topic" ] || die '--topic TOPIC is required'
  [ -n "$issue" ] || [ "$new" = 1 ] || \
    die 'pick a target: --issue N to reuse an issue, or --new to create one'

  # A new issue is tagged at creation, so the rung gate never sees it. The kind has to
  # be checked here or it is never checked at all.
  if [ "$new" = 1 ]; then
    local kl kcnt=0
    for kl in ${labels[@]+"${labels[@]}"}; do
      case "$kl" in kind:bug|kind:feature|kind:task) kcnt=$((kcnt + 1)) ;; esac
    done
    [ "$kcnt" -eq 1 ] || die "--new needs exactly one kind label (--label kind:bug, kind:feature or kind:task). An existing issue gets its kind from work-queue kind."
  fi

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
      return 0
    fi
    need_gh
    if [ "$(newest_marked "$issue")" = "$(cat "$tmp_marker")" ]; then
      echo "#$issue already carries this spec comment; nothing posted"
    else
      gh issue comment "$issue" --body-file "$tmp_marker" >/dev/null
      echo "#$issue: spec posted as a comment"
    fi
    echo "next: set issue: $issue and spec_in: comment in the spec frontmatter,"
    echo "      then work-queue move --issue $issue --to agent:plan --spec $spec"
    return 0
  fi

  local size; size=$(wc -c < "$tmp_body")
  [ "$size" -le "$LIMIT" ] || die "spec is $size bytes; GitHub issue bodies stop at $LIMIT. Handle it by hand: open the issue with a link to the file."

  local labelflags=()
  local l
  for l in ${labels[@]+"${labels[@]}"}; do labelflags+=(--label "$l"); done

  if [ "$dry" = 1 ]; then
    echo "WOULD create issue: $topic ($size bytes) with labels: ${labels[*]:-none}"
    return 0
  fi
  need_gh
  local url
  url=$(gh issue create --title "$topic" --body-file "$tmp_body" \
    ${labelflags[@]+"${labelflags[@]}"})
  echo "$url"
  echo "next: set issue: <number from the URL> and spec_in: body in the spec frontmatter,"
  echo "      then work-queue move --issue <number> --to agent:plan --spec $spec"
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

[ $# -ge 1 ] || die 'usage: publish_spec.sh {search|publish|recover} ...'
case "$1" in -h|--help|help) sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;; esac
sub="$1"; shift
case "$sub" in
  search)  cmd_search "$@" ;;
  publish) cmd_publish "$@" ;;
  recover) cmd_recover "$@" ;;
  *) die "unknown command: $sub" ;;
esac
