# dev-tools/artefact/artefact/cli.py
import argparse
import sys
from . import __version__, format as format_mod, hooks, paths, plan, proof, review, spec


class Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        print(f"error: {message}", file=sys.stderr)
        raise SystemExit(1)


def main(argv=None):
    parser = Parser(prog="artefact")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="group")
    sub.required = True
    plan_p = sub.add_parser("plan")
    plan_sub = plan_p.add_subparsers(dest="action")
    plan_sub.required = True
    create_p = plan_sub.add_parser("create")
    create_p.add_argument("--name", required=True)
    create_p.add_argument("--issue", type=int, default=0)
    check_p = plan_sub.add_parser("check")
    check_p.add_argument("dir")
    seal_p = plan_sub.add_parser("seal")
    seal_p.add_argument("dir")
    verify_p = plan_sub.add_parser("verify")
    verify_p.add_argument("dir")
    archive_p = plan_sub.add_parser("archive")
    archive_p.add_argument("--issue", type=int, required=True)
    archive_p.add_argument("--keep", required=True)
    archive_p.add_argument("--dry-run", action="store_true")
    progress_p = plan_sub.add_parser("progress")
    progress_p.add_argument("--plan", required=True)
    progress_p.add_argument("--init", action="store_true")
    progress_p.add_argument("--isolation", default="")
    progress_p.add_argument("--claim-issue", type=int, default=0)
    progress_p.add_argument("--artefact", default="")
    progress_p.add_argument("--task", type=int, default=0)
    progress_p.add_argument("--status", default="")
    progress_p.add_argument("--note", default="")
    progress_p.add_argument("--report", action="store_true")
    proof_p = sub.add_parser("proof")
    proof_sub = proof_p.add_subparsers(dest="action")
    proof_sub.required = True
    proof_run_p = proof_sub.add_parser("run")
    proof_run_p.add_argument("--plan", default=None)
    proof_run_p.add_argument("--spec", default=None)
    proof_run_p.add_argument("--name", default="")
    proof_run_p.add_argument("command", nargs=argparse.REMAINDER)
    proof_req_p = proof_sub.add_parser("require")
    proof_req_p.add_argument("--plan", default=None)
    proof_req_p.add_argument("--spec", default=None)
    hooks_p = sub.add_parser("hooks")
    hooks_sub = hooks_p.add_subparsers(dest="action")
    hooks_sub.required = True
    hooks_install_p = hooks_sub.add_parser("install")
    hooks_install_p.add_argument("--force", action="store_true")
    spec_p = sub.add_parser("spec")
    spec_sub = spec_p.add_subparsers(dest="action")
    spec_sub.required = True
    spec_check_p = spec_sub.add_parser("check")
    spec_check_p.add_argument("file")
    spec_check_p.add_argument("--outside-reason", default="")
    spec_drift_p = spec_sub.add_parser("drift")
    spec_drift_p.add_argument("file")
    spec_drift_p.add_argument("--plan-index", default="")
    spec_drift_p.add_argument("--target", default="")
    format_p = sub.add_parser("format")
    format_p.add_argument("--kind", required=True)
    format_p.add_argument("--target", default="file")
    format_p.add_argument("--check", default="")
    format_p.add_argument("--write", default="")
    format_p.add_argument("--body-only", action="store_true")
    format_p.add_argument("--from-file", default="")
    review_p = sub.add_parser("review")
    review_sub = review_p.add_subparsers(dest="action")
    review_sub.required = True
    review_freeze_p = review_sub.add_parser("freeze")
    review_freeze_p.add_argument("--range", default=None)
    review_freeze_p.add_argument("--commit", default=None)
    review_freeze_p.add_argument("--files", nargs="+", default=None)
    review_freeze_p.add_argument("--diff", default=None)
    review_freeze_p.add_argument("--plan", default=None)
    review_check_ledger_p = review_sub.add_parser("check-ledger")
    review_check_ledger_p.add_argument("file")
    review_check_ledger_p.add_argument("--file", action="store_true", dest="file_flag")
    review_settle_p = review_sub.add_parser("settle")
    review_settle_p.add_argument("ledger")
    review_settle_p.add_argument("--finding", type=int, required=True)
    review_settle_p.add_argument("--disposition", required=True,
                                choices=["addressed", "refuted", "deferred", "parked", "blocked"])
    review_settle_p.add_argument("--evidence", required=True)
    review_settle_p.add_argument("--force", action="store_true")
    review_status_p = review_sub.add_parser("status")
    review_status_p.add_argument("ledger")
    args = parser.parse_args(argv)
    try:
        if args.group == "plan" and args.action == "create":
            return plan.create(args.name, args.issue)
        if args.group == "plan" and args.action == "check":
            return plan.check(args.dir)
        if args.group == "plan" and args.action == "seal":
            return plan.seal(args.dir)
        if args.group == "plan" and args.action == "verify":
            return plan.verify(args.dir)
        if args.group == "plan" and args.action == "archive":
            return plan.archive(args.issue, args.keep, args.dry_run)
        if args.group == "plan" and args.action == "progress":
            return plan.progress(args.plan, init=args.init, isolation=args.isolation, claim_issue=args.claim_issue, artefact=args.artefact, task=args.task, status=args.status, note=args.note, report=args.report)
        if args.group == "proof" and args.action == "run":
            if args.spec:
                return proof.run_criteria(args.plan, args.spec)
            return proof.run(args.plan, args.name, args.command)
        if args.group == "proof" and args.action == "require":
            return proof.require(args.plan, args.spec)
        if args.group == "hooks" and args.action == "install":
            return hooks.install(args.force)
        if args.group == "spec" and args.action == "check":
            return spec.cmd_spec_check(args)
        if args.group == "spec" and args.action == "drift":
            return spec.cmd_spec_drift(args)
        if args.group == "format":
            return format_mod.cmd_format(args)
        if args.group == "review" and args.action == "freeze":
            return review.cmd_review_freeze(args)
        if args.group == "review" and args.action == "check-ledger":
            return review.cmd_review_check_ledger(args)
        if args.group == "review" and args.action == "settle":
            return review.cmd_review_settle(args)
        if args.group == "review" and args.action == "status":
            return review.cmd_review_status(args)
    except paths.Refused as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    return 1
