#!/usr/bin/env bash
# Self-contained test for the ai-path tool. Builds scratch git repos and asserts on
# printed paths and exit codes. Nothing touches the network.
set -uo pipefail

here=$(cd "$(dirname "$0")" && pwd)
ap="$here/../bin/ai-path"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

pass=0 fail=0
ok() { pass=$((pass + 1)); printf '  ok   %s\n' "$1"; }
bad() { fail=$((fail + 1)); printf '  FAIL %s — %s\n' "$1" "${2:-}"; }
check() { [ "$2" = "$3" ] && ok "$1" || bad "$1" "expected [$3] got [$2]"; }
contains() { case "$2" in *"$1"*) ok "$3" ;; *) bad "$3" "no '$1' in: $2" ;; esac; }

out="" err="" code=0
run() { out=$("$ap" "$@" 2>"$tmp/err"); code=$?; err=$(cat "$tmp/err"); }
repo() { rm -rf "$tmp/r"; mkdir -p "$tmp/r"; git -C "$tmp/r" init -q; cd "$tmp/r" || exit 1; }

repo
run specs
check "specs prints the default" "$out" "$(pwd -P)/.ai/specs"
[ -d "$(pwd -P)/.ai/specs" ] && ok "specs directory created" || bad "specs directory created"

while IFS='|' read -r kind want; do
  repo; run "$kind"; check "$kind default" "$out" "$(pwd -P)/$want"
done <<'PAIRS'
plans|.ai/plans
sdd|.ai/sdd
inbox|.ai/inbox
intent|.ai/intent
retros|.ai/retros
out-of-scope|.ai/out-of-scope
mockups|.ai/mockups
inline|.ai/inline
evidence|.ai/evidence
decisions|.ai/decisions
glossary|docs/glossary
study|.study
roadmap|docs/roadmap
releases|.ai/releases
brainstorm|.ai/brainstorm
candidate-constraints|.ai/candidate-constraints
fitness-functions|.ai/fitness-functions
PAIRS

repo
out=$(env -u TMPDIR "$ap" scratch 2>"$tmp/err"); code=$?
check "scratch defaults to /tmp" "$out" "$(cd /tmp && pwd -P)"
run nonsense
check "unknown kind exits 1" "$code" "1"
contains "unknown kind" "$err" "unknown kind names the failure"

mkdir -p "$tmp/plain"; cd "$tmp/plain" || exit 1
run specs
check "outside a repo exits 2" "$code" "2"
contains "not a git repository" "$err" "outside a repo names the reason"

repo
run --version
check "version prints" "$out" "$(PYTHONPATH="$here/.." python3 -c 'from ai_path import __version__; print(__version__)')"
want="$out"
out=$(PYTHONPATH="$here/.." python3 -m ai_path --version 2>"$tmp/err"); code=$?
check "module version exits 0" "$code" "0"
check "module version matches console" "$out" "$want"

run_env() { local name=$1 value=$2; shift 2; out=$(env "$name=$value" "$ap" "$@" 2>"$tmp/err"); code=$?; err=$(cat "$tmp/err"); }

repo
printf 'specs = docs/ai/specs\n' > .ai-paths
run specs
check "file overrides the default" "$out" "$(pwd -P)/docs/ai/specs"
[ -d "$(pwd -P)/docs/ai/specs" ] && ok "overridden directory created" || bad "overridden directory created"

repo
printf 'specs = docs/ai/specs\n' > .ai-paths
run_env QUEUE_SPECS_DIR from-env specs
check "environment beats the file" "$out" "$(pwd -P)/from-env"

repo
printf 'specs =\n# specs = docs/ai/specs\n' > .ai-paths
run specs
check "a blank value is not a value" "$out" "$(pwd -P)/.ai/specs"

repo
printf 'specs = other-file-dir\n' > "$tmp/elsewhere"
run_env AI_PATHS_FILE "$tmp/elsewhere" specs
check "a settings file outside a checkout decides the project" "$out" "$tmp/other-file-dir"
[ -d "$tmp/other-file-dir" ] && ok "the file's directory is the root" || bad "the file's directory is the root"

repo
printf 'specs = docs/ai/specs\n' > custom-paths
run_env AI_PATHS_FILE "$(pwd -P)/custom-paths" specs
check "a settings file inside the checkout keeps the cwd root" "$out" "$(pwd -P)/docs/ai/specs"

repo
run_env TMPDIR "$tmp/tmpdir" scratch
check "scratch follows TMPDIR" "$out" "$tmp/tmpdir"

repo
run --help
check "help exits 0" "$code" "0"
contains "specs" "$out" "help lists a kind"
run docs
check "docs exits 0" "$code" "0"
contains "out-of-scope" "$out" "docs lists out-of-scope"
contains "record-out-of-scope" "$out" "docs names the record-out-of-scope writer"
contains "plan-pack" "$out" "docs lists a human-read kind"
contains "glossary" "$out" "docs lists glossary"
contains "writing-plans" "$out" "docs names a writer"

repo
run env
check "env exits 0" "$code" "0"
contains "QUEUE_SPECS_DIR=$(pwd -P)/.ai/specs" "$out" "env prints specs"
contains "QUEUE_PLAN_INDEX=00-index.md" "$out" "env prints the plan index name"
contains "AI_INTENT_DIR=$(pwd -P)/.ai/intent" "$out" "env prints the intent directory"

repo
run specs --name 2026-12-06-ai-path
check "name appends one segment" "$out" "$(pwd -P)/.ai/specs/2026-12-06-ai-path"
[ -d "$(pwd -P)/.ai/specs/2026-12-06-ai-path" ] && ok "named directory created" || bad "named directory created"

repo
run specs --name ../escape
check "an escaping name exits 1" "$code" "1"
contains "one path segment" "$err" "an escaping name names the reason"
[ -d "$tmp/escape" ] && bad "escaping name created nothing" "$tmp/escape exists" || ok "escaping name created nothing"

repo
run specs --name /absolute
check "an absolute name exits 1" "$code" "1"

repo
mkdir -p "$tmp/other"
run specs --root "$tmp/other"
check "--root selects the checkout" "$out" "$tmp/other/.ai/specs"

repo
git -c user.email=t@example.com -c user.name=t commit --allow-empty -q -m init
git worktree add "$tmp/wt" -q
cd "$tmp/wt" || exit 1
run specs
check "a worktree shares the main .ai" "$out" "$tmp/r/.ai/specs"

printf 'shared = false\n' > .ai-paths
run specs
check "shared = false stays local" "$out" "$(pwd -P)/.ai/specs"

cd "$tmp/r" || exit 1
git worktree remove "$tmp/wt" --force

repo
git -c user.email=t@example.com -c user.name=t commit --allow-empty -q -m init
git worktree add "$tmp/wt2" -q
cd "$tmp/wt2" || exit 1
printf 'specs = docs/ai/specs\n' > .ai-paths
run specs
check "a docs path is never shared" "$out" "$(pwd -P)/docs/ai/specs"

cd "$tmp/r" || exit 1
git worktree remove "$tmp/wt2" --force

run_stdin() { local body=$1; shift; out=$(printf '%s' "$body" | "$ap" "$@" 2>"$tmp/err"); code=$?; err=$(cat "$tmp/err"); }
repo
printf 'glossary = docs/words\n' > .ai-paths
run glossary
check "glossary reads its .ai-paths key" "$out" "$(pwd -P)/docs/words"

repo
run_stdin '| Term | Definition | Avoid |
|---|---|---|
| Order | A confirmed request. | Purchase |
' put glossary --name GLOSSARY.md
check "put stores a glossary file" "$code" "0"
check "put prints the glossary path" "$out" "$(pwd -P)/docs/glossary/GLOSSARY.md"
run get glossary --name GLOSSARY.md
check "get reads the glossary file" "$out" "| Term | Definition | Avoid |
|---|---|---|
| Order | A confirmed request. | Purchase |"
run list glossary
check "list names the glossary file" "$out" "GLOSSARY.md"
today=$(date +%F)
body='# Design

Body here.
'

repo
run_stdin "$body" ai-write specs --name 2026-12-06-ai-path-design.md
check "ai-write specs prints the path" "$out" "$(pwd -P)/.ai/specs/2026-12-06-ai-path-design.md"
spec=$(pwd -P)/.ai/specs/2026-12-06-ai-path-design.md
check "specs opens the frontmatter" "$(head -1 "$spec")" "---"
check "specs names the topic" "$(sed -n '/^topic:/p' "$spec")" "topic: ai-path"
contains "status: draft" "$(cat "$spec")" "specs writes status: draft"
contains "issue: 0" "$(cat "$spec")" "specs writes issue: 0"
contains "spec_in: body" "$(cat "$spec")" "specs writes spec_in: body"
check "an empty repo has no trailing space" "$(grep -c '^repo:$' "$spec")" "1"
contains "Body here." "$(cat "$spec")" "specs keeps the body"

repo
run_stdin "$body" ai-write specs --name 2026-12-06-120608-ai-path-design.md
spec_timed=$(pwd -P)/.ai/specs/2026-12-06-120608-ai-path-design.md
check "a timestamped spec name derives a clean topic" "$(sed -n '/^topic:/p' "$spec_timed")" "topic: ai-path"

repo
run_stdin '# Missing label

It broke.
' ai-write inbox --name 2026-12-06-missing-label.md --field kind=bug
inbox=$(pwd -P)/.ai/inbox/2026-12-06-missing-label.md
contains "status: local-only" "$(cat "$inbox")" "inbox writes status: local-only"
contains "captured: $today" "$(cat "$inbox")" "inbox writes today"
contains "title: Missing label" "$(cat "$inbox")" "inbox takes the title from the heading"
contains "kind: bug" "$(cat "$inbox")" "--field overrides a default"

repo
run_stdin '# Kind free

It broke.
' ai-write inbox --name 2026-12-06-kind-free.md --field kind=
inbox_free=$(pwd -P)/.ai/inbox/2026-12-06-kind-free.md
check "an explicit empty kind writes no kind line" "$(grep -c '^kind:' "$inbox_free" || true)" "0"
contains "status: local-only" "$(cat "$inbox_free")" "empty kind keeps status: local-only"
contains "captured: $today" "$(cat "$inbox_free")" "empty kind keeps captured today"
contains "title: Kind free" "$(cat "$inbox_free")" "empty kind keeps the title"

repo
run_stdin 'An intent.' ai-write intent --name billing.md
intent=$(pwd -P)/.ai/intent/billing.md
contains "slug: billing" "$(cat "$intent")" "intent writes the slug"
contains "revision: 1" "$(cat "$intent")" "intent writes revision: 1"
contains "updated: $today" "$(cat "$intent")" "intent writes today"
contains "epic: 0" "$(cat "$intent")" "intent writes epic: 0"
contains "triage: open" "$(cat "$intent")" "intent writes triage: open"

repo
run_stdin '# Inline entry gate

Objective: the login form keeps the typed email.
' ai-write inline --name 2026-12-08-login-email.md
inline=$(pwd -P)/.ai/inline/2026-12-08-login-email.md
check "inline writes one file" "$code" "0"
check "inline names the path it wrote" "$out" "$inline"
contains "topic: login-email" "$(cat "$inline")" "inline writes the topic"
contains "status: draft" "$(cat "$inline")" "inline writes status: draft"
check "an empty repo has no trailing space" "$(grep -c '^repo:$' "$inline")" "1"
contains "date: $today" "$(cat "$inline")" "inline writes today"
check "the keys keep their order" "$(sed -n '2,5p' "$inline" | cut -d: -f1 | tr '\n' ' ')" "topic status repo date "
contains "Objective: the login form" "$(cat "$inline")" "inline keeps the body"

repo
run_stdin '# Done

x.
' ai-write inline --name 2026-12-08-login-email.md --field status=done
contains "status: done" "$(cat "$(pwd -P)/.ai/inline/2026-12-08-login-email.md")" "status flips to done"

repo
run_env AI_EVIDENCE_DIR from-env evidence
check "evidence reads its environment variable" "$out" "$(pwd -P)/from-env"

repo
git -c user.email=t@example.com -c user.name=t commit --allow-empty -q -m init
git worktree add "$tmp/evwt" -q
cd "$tmp/evwt" || exit 1
run evidence
check "an evidence bundle is shared with the main checkout" "$out" "$tmp/r/.ai/evidence"
cd "$tmp/r" || exit 1
git worktree remove "$tmp/evwt" --force

repo
printf 'candidate-constraints = notes/cc\n' > .ai-paths
run candidate-constraints
check "candidate-constraints reads its .ai-paths key" "$out" "$(pwd -P)/notes/cc"

repo
run_stdin 'Candidates.
' put candidate-constraints --name 2026-12-23-120000-billing-candidates.md
check "put stores a candidate constraints file" "$code" "0"
run get candidate-constraints --name 2026-12-23-120000-billing-candidates.md
check "get reads the candidate constraints file" "$out" "Candidates."
run list candidate-constraints
check "list names the candidate constraints file" "$out" "2026-12-23-120000-billing-candidates.md"

repo
run_env AI_CANDIDATE_CONSTRAINTS_DIR from-env candidate-constraints
check "candidate-constraints reads its environment variable" "$out" "$(pwd -P)/from-env"

repo
run env
contains "AI_CANDIDATE_CONSTRAINTS_DIR=$(pwd -P)/.ai/candidate-constraints" "$out" "env prints the candidate-constraints directory"

repo
printf 'fitness-functions = notes/ff\n' > .ai-paths
run fitness-functions
check "fitness-functions reads its .ai-paths key" "$out" "$(pwd -P)/notes/ff"

repo
run_stdin 'Fitness definitions.
' put fitness-functions --name 2026-12-25-120000-billing-fitness.md
check "put stores a fitness functions file" "$code" "0"
run get fitness-functions --name 2026-12-25-120000-billing-fitness.md
check "get reads the fitness functions file" "$out" "Fitness definitions."
run list fitness-functions
check "list names the fitness functions file" "$out" "2026-12-25-120000-billing-fitness.md"

repo
run_env AI_FITNESS_FUNCTIONS_DIR from-env fitness-functions
check "fitness-functions reads its environment variable" "$out" "$(pwd -P)/from-env"

repo
run env
contains "AI_FITNESS_FUNCTIONS_DIR=$(pwd -P)/.ai/fitness-functions" "$out" "env prints the fitness-functions directory"

repo
printf 'brainstorm = notes/bw\n' > .ai-paths
run brainstorm
check "brainstorm reads its .ai-paths key" "$out" "$(pwd -P)/notes/bw"

repo
run_env AI_BRAINSTORM_DIR from-env brainstorm
check "brainstorm reads its environment variable" "$out" "$(pwd -P)/from-env"

repo
run env
contains "AI_BRAINSTORM_DIR=$(pwd -P)/.ai/brainstorm" "$out" "env prints the brainstorm directory"

repo
git -c user.email=t@example.com -c user.name=t commit --allow-empty -q -m init
git worktree add "$tmp/bwvt" -q
cd "$tmp/bwvt" || exit 1
run brainstorm
check "a brainstorm session dir is shared with the main checkout" "$out" "$tmp/r/.ai/brainstorm"
cd "$tmp/r" || exit 1
git worktree remove "$tmp/bwvt" --force

repo
printf 'releases = notes/rel\n' > .ai-paths
run releases
check "releases reads its .ai-paths key" "$out" "$(pwd -P)/notes/rel"

repo
run_stdin 'Note.
' put releases --name 2026-12-12-101731-note.md
check "put stores a release note" "$code" "0"
run get releases --name 2026-12-12-101731-note.md
check "get reads the release note" "$out" "Note."
run list releases
check "list names the release note" "$out" "2026-12-12-101731-note.md"

repo
run env
contains "AI_RELEASES_DIR=$(pwd -P)/.ai/releases" "$out" "env prints the releases directory"

repo
git -c user.email=t@example.com -c user.name=t commit --allow-empty -q -m init
git worktree add "$tmp/rlvt" -q
cd "$tmp/rlvt" || exit 1
run_stdin 'Note.
' put releases --name 2026-12-12-101731-wt.md
check "a release note from a worktree lands in the main checkout" "$out" \
  "$tmp/r/.ai/releases/2026-12-12-101731-wt.md"
cd "$tmp/r" || exit 1
git worktree remove "$tmp/rlvt" --force

repo
run_stdin '# E

x.
' ai-write evidence --name 2026-12-08-t.md
check "ai-write refuses a kind with no frontmatter contract" "$code" "1"
contains "does not write" "$err" "ai-write refuses evidence"

repo
run_stdin "$body" ai-write specs --name 2026-12-06-x-design.md
run_stdin "$body" ai-write specs --name 2026-12-06-x-design.md
check "an existing file exits 1" "$code" "1"
contains "exists" "$err" "an existing file names the reason"
run_stdin "$body" ai-write specs --name 2026-12-06-x-design.md --force
check "--force overwrites" "$code" "0"

repo
run_stdin "$body" ai-write plans --name 2026-12-06-x.md
check "a kind without frontmatter exits 1" "$code" "1"
run_stdin "$body" ai-write specs
check "a missing --name exits 1" "$code" "1"
run_stdin '' ai-write specs --name empty.md
check "an empty body exits 1" "$code" "1"

echo "T-identity"
repo
run project
check "project prints the cwd name" "$(sed -n 's/^name=//p' <<<"$out")" "$(basename "$(pwd -P)")"
check "project prints the root" "$(sed -n 's/^root=//p' <<<"$out")" "$(pwd -P)"
check "project prints the source" "$(sed -n 's/^source=//p' <<<"$out")" "cwd"
proj=$(pwd -P)

mkdir -p "$tmp/plain"; cd "$tmp/plain" || exit 1
run project
check "project outside a repo exits 2" "$code" "2"
contains "not a git repository" "$err" "the refusal names the reason"
run project --project "$proj"
check "the flag sets the name to the basename" "$(sed -n 's/^name=//p' <<<"$out")" "$(basename "$proj")"
check "the flag sets the root" "$(sed -n 's/^root=//p' <<<"$out")" "$proj"
check "the flag sets the source" "$(sed -n 's/^source=//p' <<<"$out")" "flag"
run specs --project "$proj"
check "a project path works outside the checkout" "$out" "$proj/.ai/specs"
run project --project "$proj" --root "$proj"
check "both selectors are refused" "$code" "1"

mkdir -p "$tmp/aihome" "$tmp/democonf"
printf 'specs = confdir\n' > "$tmp/democonf/custom"
cat > "$tmp/aihome/projects.toml" <<EOF
[projects.demo]
root = "$proj"
settings = "$tmp/democonf/custom"
EOF
out=$(env AI_PATH_HOME="$tmp/aihome" "$ap" project --project demo 2>"$tmp/err"); code=$?
check "the registry names the root" "$(sed -n 's/^root=//p' <<<"$out")" "$proj"
out=$(env AI_PATH_HOME="$tmp/aihome" "$ap" specs --project demo 2>"$tmp/err"); code=$?
check "registry settings decide the location" "$out" "$proj/confdir"
out=$(env AI_PATH_HOME="$tmp/aihome" AI_PATH_PROJECT=demo "$ap" project 2>"$tmp/err"); code=$?
check "the environment names the project" "$(sed -n 's/^source=//p' <<<"$out")" "env"
out=$(env AI_PATH_HOME="$tmp/aihome" AI_PATH_PROJECT=demo "$ap" specs 2>"$tmp/err"); code=$?
check "the environment resolves the specs directory" "$out" "$proj/confdir"
out=$(env AI_PATH_HOME="$tmp/aihome" AI_PATH_PROJECT=no-such-project "$ap" project 2>"$tmp/err"); code=$?
check "an unknown environment project exits 2" "$code" "2"

cd "$proj" || exit 1
run env
check "env names the project first" "$(sed -n '1p' <<<"$out")" "AI_PATH_PROJECT=$(basename "$proj")"
check "env names the root second" "$(sed -n '2p' <<<"$out")" "AI_PATH_ROOT=$proj"
contains "QUEUE_SPECS_DIR=$proj/.ai/specs" "$out" "env keeps the specs line"

repo

echo "T-store"
repo
printf 'store = fs\n' > .ai-paths
run specs
check "an explicit fs behaves like no setting" "$out" "$(pwd -P)/.ai/specs"

repo
printf 'store.specs = fs\n' > .ai-paths
run specs
check "a per-kind fs behaves like no setting" "$out" "$(pwd -P)/.ai/specs"

repo
printf 'store = s3\n' > .ai-paths
run specs
check "an unknown backend exits 1" "$code" "1"
contains "known backends: fs" "$err" "the refusal lists the known backends"
[ -d .ai/specs ] && bad "an unknown backend wrote nothing" || ok "an unknown backend wrote nothing"
run env
check "env refuses an unknown backend" "$code" "1"

repo
run_env AI_PATHS_STORE s3 specs
check "AI_PATHS_STORE sets the store" "$code" "1"
contains "known backends" "$err" "the store environment variable applies"

repo
python3 - "$tmp/r" "$here/../.." <<'PY'
import io, os, sys
sys.path.insert(0, os.path.join(sys.argv[2], "ai-path"))
from ai_path import cli, project, store

failures = []
def check(name, got, want):
    if got != want:
        failures.append(f"{name}: expected {want!r}, got {got!r}")

def run_cli(argv):
    out, err = io.StringIO(), io.StringIO()
    old_out, old_err = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = out, err
    try:
        code = cli.main(argv)
    finally:
        sys.stdout, sys.stderr = old_out, old_err
    return code, out.getvalue(), err.getvalue()

class Stub:
    def __init__(self, project, kind):
        self.kind = kind
    def put(self, kind, name, body, force=False):
        return f"stub:{name}"
    def get(self, kind, name):
        raise store.Missing(f"no such artefact: {kind}/{name}")
    def list(self, kind):
        return []
    def address(self):
        return "stub:stub"

saved = store.BACKENDS
store.BACKENDS = {"fs": store.FileBackend, "stub": Stub}
try:
    with open(".ai-paths", "w") as handle:
        handle.write("store.specs = stub\nspecs = docs/x\n")
    try:
        store.backend_for(project.resolve(sys.argv[1]), "specs")
        check("dead configuration refused", "no refusal", "Refused")
    except store.Refused as refusal:
        check("dead configuration names the kind", "kind specs names backend stub" in str(refusal), True)
    with open(".ai-paths", "w") as handle:
        handle.write("store.specs = stub\n")
    code, _out, err = run_cli(["specs"])
    check("the shim refuses a non-file kind", code, 1)
    check("the shim names the backend", "kind specs is served by stub" in err, True)
    check("the shim names the replacements", "ai-path get and ai-path list" in err, True)
    code, out, _err = run_cli(["env"])
    check("env skips a non-file kind", "QUEUE_SPECS_DIR" in out, False)
    check("env keeps the file kinds", "QUEUE_PLANS_DIR" in out, True)
    code, out, _err = run_cli(["address", "specs"])
    check("address still answers", out.strip(), "stub:stub")
finally:
    store.BACKENDS = saved
if failures:
    print("\n".join(failures))
    sys.exit(1)
PY
check "the store contract holds" "$?" "0"

echo "T-artefacts"
repo
run_stdin 'Stored body.
' put specs --name 2026-12-11-note.md
check "put prints the ref" "$out" "$(pwd -P)/.ai/specs/2026-12-11-note.md"
check "put wrote the body alone" "$(cat .ai/specs/2026-12-11-note.md; printf x)" "Stored body.
x"
run get specs --name 2026-12-11-note.md
check "get prints the body" "$out" "Stored body."
run_stdin 'Second.
' put specs --name 2026-12-11-note.md
check "put on an existing name exits 1" "$code" "1"
contains "exists; pass --force" "$err" "the conflict names the fix"
run_stdin 'Second.
' put specs --name 2026-12-11-note.md --force
check "--force overwrites" "$(cat .ai/specs/2026-12-11-note.md; printf x)" "Second.
x"
run_stdin 'Other.
' put specs --name 2026-12-11-other.md
run list specs
check "list is sorted, one per line" "$out" "2026-12-11-note.md
2026-12-11-other.md"
run get specs --name absent.md
check "get on a missing name exits 1" "$code" "1"
contains "no such artefact" "$err" "the miss names the artefact"
run list inbox
check "list of an empty kind prints nothing" "$out" ""
[ -d .ai/inbox ] && bad "list created nothing" || ok "list created nothing"
run address specs
check "address prefixes the backend" "$out" "fs:$(pwd -P)/.ai/specs"
run_stdin '' put specs --name empty.md
check "an empty body exits 1" "$code" "1"
run_stdin 'x
' put specs --name ../escape
check "an escaping name exits 1" "$code" "1"
run_stdin 'x
' put nonsense --name x.md
check "put refuses an unknown kind" "$code" "1"
rm -f "${TMPDIR:-/tmp}/t.md"
run_stdin 'Scratch.
' put scratch --name t.md
check "put writes scratch" "$code" "0"
run get scratch --name t.md
check "get reads scratch" "$out" "Scratch."
run_stdin 'x
' put evidence --name 2026-12-11-e.md
check "put writes a kind with no frontmatter contract" "$code" "0"

readme=$(cat "$here/../README.md" 2>/dev/null)
[ -f "$here/../pyproject.toml" ] && ok "pyproject exists" || bad "pyproject exists"
check "the version is one place" "$("$ap" --version)" "$(PYTHONPATH="$here/.." python3 -c 'from ai_path import __version__; print(__version__)')"
for word in docs env ai-write "--version" glossary; do
  contains "$word" "$readme" "the README names $word"
done

printf '\n%d passed, %d failed\n' "$pass" "$fail"
[ "$fail" -eq 0 ]
