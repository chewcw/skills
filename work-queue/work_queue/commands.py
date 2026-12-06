"""The subcommand bodies.

Kept in one module so the dispatch table in cli.py stays a table.
"""

import json
import os
import re
import socket
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path

from . import artefacts, gates, gh, labels


def _opt(args, name, default=None):
    """Value of --name, or default. The last occurrence wins, as in the shell script."""
    value = default
    i = 0
    while i < len(args):
        if args[i] == name:
            value = args[i + 1] if i + 1 < len(args) else None
            i += 2
            continue
        i += 1
    return value


def _unknown(args, known):
    """Raise on the first argument the subcommand does not know."""
    for a in args:
        if a not in known:
            gh.die(f"unknown option: {a}")


def _deps(body, open_numbers):
    """Issue numbers named in a `Depends on` section of the body."""
    inside = False
    found = []
    for line in body.split("\n"):
        if re.match(r"^#+ *(Depends on|Blocked by)", line, re.I):
            inside = True
        elif re.match(r"^#+", line):
            inside = False
        elif inside:
            found += [int(m[1:]) for m in re.findall(r"#[0-9]+", line)]
    return found


def cmd_list(args, dry):
    stage = _opt(args, "--stage")
    as_json = "--json" in args
    _unknown([a for a in args if a != "--json"], {"--stage", stage})
    if not stage:
        gh.die("usage: work-queue list --stage <label>")
    if not labels.is_queue(stage):
        gh.die(f"'{stage}' is not a queue label")
    gh.need_gh()

    issues = gh.list_json(state="open", fields="number,title,body,labels,assignees")
    open_numbers = [i["number"] for i in issues]
    for issue in issues:
        names = [l["name"] for l in issue.get("labels", [])]
        if stage not in names:
            continue
        deps = _deps(issue.get("body") or "", open_numbers)
        # An issue with an open blocker is not in the frontier, so it is not listed.
        if [d for d in deps if d in open_numbers]:
            continue
        if as_json:
            print(
                json.dumps(
                    {
                        "number": issue["number"],
                        "title": issue["title"],
                        "assignees": [a["login"] for a in issue.get("assignees", [])],
                        "blocked_by": deps,
                    },
                    separators=(",", ":"),
                )
            )
        else:
            print(
                "{}\t{}\t{}".format(
                    issue["number"],
                    issue["title"],
                    ",".join(a["login"] for a in issue.get("assignees", [])),
                )
            )
    return 0


def _claim_body(stage, me, harness, session):
    lines = [f"claim: {me}", "", f"- work: {stage.split(':', 1)[1]}", f"- harness: {harness}"]
    if session:
        lines.append(f"- session: {session}")
    lines.append("- started: " + datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    lines.append("- host: " + (socket.gethostname().split(".")[0] or "host"))
    return "\n".join(lines)


def _findings_of(stage, target):
    """The artefact line and the next-skill line for a claimed issue."""
    if stage == "agent:spec":
        path = artefacts.spec_path_for(target)
        if not path:
            art = f"issue #{target} (no spec file yet)"
        else:
            status = artefacts.frontmatter_field(path, "status") or "missing"
            gate = artefacts.frontmatter_field(path, "gate")
            art = f"spec {path} (status: {status}" + (f", gate: {gate})" if gate else ")")
        nxt = "grill-to-spec (ask the human to run /skill:grill-to-spec) or spec-from-issue"
    elif stage == "agent:plan":
        art = artefacts.spec_path_for(target)
        nxt = "writing-plans"
    elif stage == "agent:build":
        art = artefacts.plan_dir_for(target)
        nxt = "executing-plans"
    else:
        art = f"issue #{target}"
        nxt = "triage"
    return art or "none found — see work-queue verify", nxt


def cmd_claim(args, dry):
    stage = _opt(args, "--stage")
    want = _opt(args, "--issue")
    harness = _opt(args, "--harness")
    session = _opt(args, "--session")
    if not stage:
        gh.die("usage: work-queue claim --stage <label> [--issue N] [--harness NAME] [--session NAME]")
    if not labels.is_queue(stage):
        gh.die(f"'{stage}' is not a queue label")
    gh.need_gh()
    labels.ensure_labels(dry)

    me = gh.out(["api", "user", "--jq", ".login"])
    if not me:
        gh.envfail("cannot determine the logged-in account")
    if not harness:
        harness = gh.detect_harness()
    if not session:
        session = os.environ.get("PI_SESSION_ID") or ""

    body = _claim_body(stage, me, harness, session)

    if want:
        target = want
        current = labels.labels_of(target)
        if not labels.has_label(current, stage):
            gh.die(f"#{target} is not at {stage}")
    else:
        target = ""
        for row in _frontier_rows(stage):
            if not row["assignees"]:
                target = row["number"]
                break
    if not target:
        print(f"nothing claimable at {stage}")
        return 0

    gh.ghm(["issue", "edit", str(target), "--add-assignee", "@me"], dry)
    gh.ghm(["issue", "comment", str(target), "--body", body], dry)

    if dry:
        print(f"would claim #{target}")
        return 0

    # The first line is the only part of the comment the race check parses.
    newest = gh.out(
        [
            "issue",
            "view",
            str(target),
            "--json",
            "comments",
            "--jq",
            '[.comments[].body | select(startswith("claim:"))] | last // ""',
        ]
    )
    first = newest.split("\n")[0]
    if not (first == f"claim: {me}" or first.startswith(f"claim: {me} ")):
        gh.run(["issue", "edit", str(target), "--remove-assignee", "@me"])
        gh.die(f"lost the claim on #{target} to: {newest or 'another runner'}")

    art, nxt = _findings_of(stage, target)
    print(f"claimed #{target}")
    print(f"artefact: {art}")
    print(f"next:     {nxt}")
    return 0


def _frontier_rows(stage):
    """The same frontier cmd_list prints, as dicts, without printing."""
    issues = gh.list_json(state="open", fields="number,title,body,labels,assignees")
    open_numbers = [i["number"] for i in issues]
    rows = []
    for issue in issues:
        if stage not in [l["name"] for l in issue.get("labels", [])]:
            continue
        deps = _deps(issue.get("body") or "", open_numbers)
        if [d for d in deps if d in open_numbers]:
            continue
        rows.append(
            {
                "number": issue["number"],
                "title": issue["title"],
                "assignees": [a["login"] for a in issue.get("assignees", [])],
                "blocked_by": deps,
            }
        )
    return rows


def cmd_move(args, dry):
    n = _opt(args, "--issue")
    to = _opt(args, "--to")
    spec = _opt(args, "--spec")
    plan = _opt(args, "--plan")
    reason = _opt(args, "--reason")
    _unknown(args, {"--issue", n, "--to", to, "--spec", spec, "--plan", plan, "--reason", reason})
    if not n or not to:
        gh.die("usage: work-queue move --issue N --to <label>")
    if not labels.is_vocab(to):
        gh.die(f"'{to}' is not in the vocabulary (see: work-queue init --help)")
    gh.need_gh()

    # One precondition for every rung, separate from the evidence each rung demands.
    if to.startswith("agent:"):
        gates.gate_kind(n)

    if to == "agent:spec":
        gates.gate_scope(n)
    elif to == "agent:plan":
        gates.gate_spec(spec, n)
    elif to == "agent:build":
        gates.gate_plan(plan, n)
    elif to.startswith("human:"):
        if not reason:
            gh.die(f"--reason is required to move to {to}")

    if labels.is_queue(to):
        labels.apply_queue_label(n, to, dry)
        labels.clear_assignees(n, dry)
        if reason:
            gh.ghm(["issue", "comment", str(n), "--body", f"Moved to {to}: {reason}"], dry)
    else:
        labels.ensure_labels(dry)
        labels.add_label(n, to, dry)
        print(f"#{n} → {to}")
    return 0


def slug_of(title):
    import re as _re

    text = _re.sub(r"^(bug|idea|scope|spec|intent):\s*", "", title or "")
    text = text.lower()
    text = _re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def record_rejection(n, slug, note, dry):
    path = Path(".ai/out-of-scope") / f"{slug}.md"
    if dry:
        print(f"would: write {path}")
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    if not path.exists():
        path.write_text(
            f"# {slug}\n\n## Decision\nRejected on {today}, from #{n}. {note}\n\n## Issues\n"
        )
    with path.open("a") as handle:
        handle.write(f"- #{n}: {today}, {note}\n")
    print(f"recorded in {path}")


def cmd_close(args, dry):
    states = {"done": "completed", "wontfix": "not planned", "dup": "duplicate", "deferred": "not planned"}
    n = _opt(args, "--issue")
    reason = _opt(args, "--reason")
    note = _opt(args, "--note")
    of = _opt(args, "--of")
    concept = _opt(args, "--concept")
    if not n:
        gh.die("--issue N is required")
    if reason not in states:
        gh.die("--reason must be done, wontfix, dup or deferred")
    gh.need_gh()

    folded = reason
    if reason == "dup" and of:
        folded = f"dup of #{of}"
    elif note:
        folded = f"{reason}: {note}"
    body = f"Closing: {folded}"

    if reason == "wontfix":
        slug = concept or slug_of(gh.out(["issue", "view", str(n), "--json", "title", "--jq", ".title"]))
        if not slug:
            gh.die(f"could not derive a concept name for #{n}, pass --concept SLUG")
        record_rejection(n, slug, note or "no reason given", dry)
        body += f"\n- recorded in .ai/out-of-scope/{slug}.md"

    gh.ghm(["issue", "comment", str(n), "--body", body], dry)
    gh.ghm(["issue", "close", str(n), "--reason", states[reason]], dry)
    labels.clear_assignees(n, dry)

    current = labels.labels_of(n)
    for name in labels.vocab_names():
        if labels.is_queue(name) and labels.has_label(current, name):
            labels.remove_label(n, name, dry)
    if reason == "deferred":
        labels.ensure_labels(dry)
        labels.add_label(n, "deferred", dry)
    else:
        labels.remove_label(n, "deferred", dry)
    print(f"#{n} closed ({reason})")
    return 0


def cmd_reopen(args, dry):
    n = _opt(args, "--issue")
    reason = _opt(args, "--reason")
    if not n:
        gh.die("--issue N is required")
    if not reason:
        gh.die("--reason TEXT is required")
    gh.need_gh()
    r = gh.ghm(["issue", "reopen", str(n)], dry)
    if r is not None and r.returncode != 0:
        gh.drift(f"could not reopen #{n}")
    labels.remove_label(n, "deferred", dry)
    labels.apply_queue_label(n, "human:triage", dry)
    gh.ghm(["issue", "comment", str(n), "--body", f"Reopened: {reason}"], dry)
    labels.clear_assignees(n, dry)
    return 0


def cmd_park(args, dry):
    n = _opt(args, "--issue")
    to = _opt(args, "--to")
    reason = _opt(args, "--reason")
    if not n:
        gh.die("--issue N is required")
    if to not in ("human:triage", "human:info"):
        gh.die("--to must be human:triage or human:info")
    if not reason:
        gh.die("--reason TEXT is required")
    gh.need_gh()
    gh.ghm(["issue", "comment", str(n), "--body", f"Parked at {to}: {reason}"], dry)
    labels.apply_queue_label(n, to, dry)
    labels.clear_assignees(n, dry)
    return 0


def cmd_kind(args, dry):
    n = _opt(args, "--issue")
    to = _opt(args, "--to")
    if not n:
        gh.die("--issue N is required")
    if not labels.is_item_kind(to):
        gh.die("--to must be one of: " + " ".join(labels.ITEM_KINDS))
    gh.need_gh()
    labels.ensure_labels(dry)
    current = labels.labels_of(n)
    # The axis holds one value, so the previous answer is removed rather than stacked.
    for name in labels.ITEM_KINDS:
        if name != to and labels.has_label(current, name):
            labels.remove_label(n, name, dry)
    labels.add_label(n, to, dry)
    print(f"#{n} kind: {to.split(':', 1)[1]}")
    return 0
