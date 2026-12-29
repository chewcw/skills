import os
import sys

from . import __version__, errors, labels, tracker
from . import commands, verify


def detect_harness():
    """Coding-agent markers, first match wins."""
    if os.environ.get("PI_CODING_AGENT") or os.environ.get("AI_AGENT") == "pi":
        return "pi"
    if os.environ.get("CLAUDECODE"):
        return "claude-code"
    if os.environ.get("OPENCODE"):
        return "opencode"
    if os.environ.get("COPILOT_CLI"):
        return "copilot-cli"
    return "unknown"

# One line each, taken from the usage block of the shell script this replaces.
USAGE = {
    "init": "init",
    "list": "list --stage LABEL [--json]",
    "search": "search --query TEXT [--match keyword|regex] [--state open|closed|all] [--json [FIELDS]]",
    "claim": "claim --stage LABEL [--issue N] [--harness NAME] [--session NAME]",
    "release": "release --issue N | --stale --reason TEXT",
    "create": "create --title T --body-file F [--kind K] [--priority P] [--park LABEL] [--label L] [--allow-duplicate]",
    "record": "record --issue N --artefact PATH",
    "comment": "comment --issue N --body-file F [--marker spec|triage]",
    "chronicle": "chronicle --issue N --step revalidate|plan-sealed --detail key=value [--detail key=value]",
    "edit-body": "edit-body --issue N --body-file F",
    "sync-spec": "sync-spec --spec F [--outside-reason TEXT]",
    "verify-spec-sync": "verify-spec-sync --spec F [--outside-reason TEXT]",
    "verify-slice": "verify-slice --issue N --spec F --plan <dir>/00-index.md --branch B [--base REF] [--outside-reason TEXT]",
    "publish-spec": "publish-spec --spec F (--new --kind K --priority P | --issue N [--kind K] [--priority P]) [--topic T] [--label L] [--outside-reason TEXT]",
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
    labels.ensure_labels(dry)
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
DISPATCH["comment"] = commands.cmd_comment
DISPATCH["chronicle"] = commands.cmd_chronicle
DISPATCH["edit-body"] = commands.cmd_edit_body
DISPATCH["sync-spec"] = commands.cmd_sync_spec
DISPATCH["verify-spec-sync"] = commands.cmd_verify_spec_sync
DISPATCH["verify-slice"] = commands.cmd_verify_slice
DISPATCH["publish-spec"] = commands.cmd_publish_spec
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
