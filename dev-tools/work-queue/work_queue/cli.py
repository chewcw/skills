import os
import sys

from . import __version__, errors, labels, tracker
from . import commands, verify
# First matching row wins.
HARNESS_MARKERS = (
    ("pi-roam", (("PI_ROAM", None),), "PI_ROAM_SESSION_ID"),
    ("kilo-code", (("KILO_PID", None),), ""),
    ("pi", (("PI_CODING_AGENT", None), ("AI_AGENT", "pi")), "PI_SESSION_ID"),
    ("claude-code", (("CLAUDECODE", None),), "CLAUDE_CODE_SESSION_ID"),
    ("codex", (("CODEX_SESSION_ID", None), ("CODEX_VERSION", None)), "CODEX_SESSION_ID"),
    ("opencode", (("OPENCODE", None),), "OPENCODE_SESSION_ID"),
    ("copilot-cli", (("COPILOT_CLI", None),), "COPILOT_AGENT_SESSION_ID"),
    ("qwen-code", (("QWEN_CODE_CLI", None),), "QWEN_CODE_SESSION_ID"),
    ("goose", (("AGENT", "goose"), ("GOOSE_TERMINAL", None)), "AGENT_SESSION_ID"),
)


def detect_harness():
    """Harness name from the first matching marker row, or \"unknown\"."""
    for harness, markers, _session in HARNESS_MARKERS:
        for name, exact in markers:
            value = os.environ.get(name, "")
            if value and (exact is None or value == exact):
                return harness
    return "unknown"


def session_variable(harness):
    """Session variable name for a harness, or \"\" when the row has none."""
    for name, _markers, session in HARNESS_MARKERS:
        if name == harness:
            return session
    return ""


# One line each, taken from the usage block of the shell script this replaces.
USAGE = {
    "init": "init",
    "list": "list --stage LABEL [--json]",
    "search": "search --query TEXT [--match keyword|regex] [--state open|closed|all] [--json [FIELDS]]",
    "claim": "claim --stage LABEL [--issue N] [--harness NAME] [--session NAME]",
    "release": "release --issue N | --stale --reason TEXT",
    "create": "create --title T --body-file F [--kind K] [--priority P] [--park LABEL] [--label L] [--allow-duplicate]",
    "record": "record --issue N --artefact PATH",
    "record-out-of-scope": "record-out-of-scope --spec F",
    "comment": "comment --issue N --body-file F [--marker spec|triage]",
    "chronicle": "chronicle --issue N --step revalidate|plan-sealed --detail key=value [--detail key=value]",
    "edit-body": "edit-body --issue N --body-file F",
    "sync-spec": "sync-spec --spec F [--outside-reason TEXT]",
    "verify-spec-sync": "verify-spec-sync --spec F [--outside-reason TEXT]",
    "verify-slice": "verify-slice --issue N --spec F --plan <dir>/00-index.md --branch B [--base REF] [--outside-reason TEXT]",
    "publish-spec": "publish-spec --spec F (--new --kind K --priority P | --issue N [--kind K] [--priority P]) [--topic T] [--label L] [--outside-reason TEXT]",
    "approve-spec": "approve-spec --issue N --spec F [--outside-reason TEXT]",
    "approval-hash": "approval-hash --issue N --spec F [--outside-reason TEXT]",
    "recover-spec": "recover-spec --issue N [--write]",
    "revise-spec": "revise-spec --issue N --spec PATH --reason TEXT",
    "icebox": "icebox",
    "move": "move --issue N --to LABEL [--spec F] [--plan F] [--reason TEXT] [--outside-reason TEXT]",
    "park": "park --issue N --to human:triage|human:info|human:question --reason TEXT",
    "kind": "kind --issue N --to kind:bug|kind:feature|kind:task|kind:epic",
    "priority": "priority --issue N --to priority:urgent|high|normal|low",
    "link": "link --issue N (--blocked-by M | --parent M)",
    "close": "close --issue N --reason done|wontfix|dup|deferred [--note TEXT] [--of N] [--concept SLUG] [--pr P] [--branch B [--base BASE]]",
    "reopen": "reopen --issue N --reason TEXT",
    "verify": "verify [--json]",
    "wait": "wait --pr N [--timeout SECS] [--interval SECS]",
    "reconcile": "reconcile",
    "triage": "triage --issue N",
    "url": "url --issue N   print the canonical issue URL",
    "migrate": "migrate --map FILE",
    "promote": "promote --file F",
    "docs": "docs                                   print the pipeline reference",
}


def usage() -> str:
    lines = ["usage: work-queue <command> [options]", "", "commands:"]
    lines += [f"  {line}" for line in USAGE.values()]
    return "\n".join(lines)


def docs_text():
    """The pipeline reference, read from the package so an installed copy can print it."""
    from importlib import resources

    return resources.files("work_queue").joinpath("docs/pipeline.md").read_text()


def cmd_docs(args, dry):
    sys.stdout.write(docs_text())
    return 0


def cmd_init(args, dry):
    tracker.get().preflight()
    present = tracker.get().label_names()
    if present is None:
        errors.envfail("could not read the repo labels")
    configured = labels.extra_labels()
    labels.ensure_labels(dry, repair=True)
    print("vocabulary ready: " + " ".join(labels.vocab_names()) + " ")
    ensured = set(labels.vocab_names()) | {name for name, _color, _desc in labels.STATE_VOCAB}
    for name in configured:
        if name not in present and name not in ensured:
            print(f"label '{name}' is missing from the repo")
    return 0


DISPATCH = {}
DISPATCH["init"] = cmd_init
DISPATCH["docs"] = cmd_docs
DISPATCH["list"] = commands.cmd_list
DISPATCH["search"] = commands.cmd_search
DISPATCH["claim"] = commands.cmd_claim
DISPATCH["release"] = commands.cmd_release
DISPATCH["create"] = commands.cmd_create
DISPATCH["record"] = commands.cmd_record
DISPATCH["record-out-of-scope"] = commands.cmd_record_out_of_scope
DISPATCH["comment"] = commands.cmd_comment
DISPATCH["chronicle"] = commands.cmd_chronicle
DISPATCH["edit-body"] = commands.cmd_edit_body
DISPATCH["sync-spec"] = commands.cmd_sync_spec
DISPATCH["verify-spec-sync"] = commands.cmd_verify_spec_sync
DISPATCH["verify-slice"] = commands.cmd_verify_slice
DISPATCH["publish-spec"] = commands.cmd_publish_spec
DISPATCH["approve-spec"] = commands.cmd_approve_spec
DISPATCH["approval-hash"] = commands.cmd_approval_hash
DISPATCH["recover-spec"] = commands.cmd_recover_spec
DISPATCH["move"] = commands.cmd_move
DISPATCH["revise-spec"] = commands.cmd_revise_spec
DISPATCH["close"] = commands.cmd_close
DISPATCH["reopen"] = commands.cmd_reopen
DISPATCH["park"] = commands.cmd_park
DISPATCH["kind"] = commands.cmd_kind
DISPATCH["priority"] = commands.cmd_priority
DISPATCH["link"] = commands.cmd_link
DISPATCH["verify"] = verify.cmd_verify
DISPATCH["wait"] = commands.cmd_wait
DISPATCH["reconcile"] = verify.cmd_reconcile
DISPATCH["promote"] = commands.cmd_promote
DISPATCH["icebox"] = commands.cmd_icebox
DISPATCH["triage"] = commands.cmd_triage
DISPATCH["url"] = commands.cmd_url
DISPATCH["migrate"] = commands.cmd_migrate


def main(argv=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print(usage(), file=sys.stderr)
        return 1
    if args[0] in ("-h", "--help"):
        print(usage())
        return 0
    if args[0] == "--version":
        print(__version__)
        return 0

    # --dry-run is accepted anywhere in the argument list and never reaches a subcommand.
    dry = False
    rest = []
    for a in args:
        if a == "--dry-run":
            dry = True
        else:
            rest.append(a)
    if not rest:
        print(usage(), file=sys.stderr)
        return 1
    sub, rest = rest[0], rest[1:]

    handler = DISPATCH.get(sub)
    if handler is None:
        print(f"error: unknown command: {sub}", file=sys.stderr)
        return 1
    return handler(rest, dry)
