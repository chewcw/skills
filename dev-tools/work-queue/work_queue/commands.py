"""The subcommand bodies.

Kept in one module so the dispatch table in cli.py stays a table.
"""

import hashlib
import json
import math
import os
import re
import socket
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

from . import __version__, artefacts, errors, gates, labels, tracker

# Where a human parks work. `park` and `create --park` share one list, so the two
# cannot drift into accepting different labels.
PARK_TARGETS = ("human:triage", "human:info", "human:question")

# What `search --json` can ask gh for. A whitelist, so a typo is refused here with the
# list of names instead of surfacing as a gh error, and so the text output knows which
# fields it can print. `labels` comes back as gh's objects, not names.
SEARCH_FIELDS = ("number", "title", "labels", "state", "url")
SEARCH_DEFAULT_FIELDS = "number,title"
# How `--query` is read. `keyword` is the GitHub search syntax, so it stays the default.
MATCH_MODES = ("keyword", "regex")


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
            errors.die(f"unknown option: {a}")


def cmd_list(args, dry):
    stage = _opt(args, "--stage")
    as_json = "--json" in args
    _unknown([a for a in args if a != "--json"], {"--stage", stage})
    if not stage:
        errors.die("usage: work-queue list --stage <label>")
    if not labels.is_queue(stage):
        errors.die(f"'{stage}' is not a queue label")
    tracker.get().preflight()

    issues = tracker.get().list_issues(state="open")
    if issues is None:
        errors.envfail("could not list the issues")
    open_numbers = [i["number"] for i in issues]
    rows = []
    for issue in issues:
        names = issue["labels"]
        if stage not in names:
            continue
        deps = tracker.get().linked_blockers(issue["number"])
        if deps is None:
            errors.envfail(f"could not read the blockers of #{issue['number']}")
        # An issue with an open blocker is not in the frontier, so it is not listed.
        if [d for d in deps if d in open_numbers]:
            continue
        rows.append((issue, deps))

    # The frontier is ordered by how soon the work is wanted, then by issue number so
    # two items of equal priority keep a stable, explainable order.
    rows.sort(key=lambda row: (
        labels.priority_rank(labels.priority_in(" ".join(row[0]["labels"]))),
        row[0]["number"],
    ))

    for issue, deps in rows:
        if as_json:
            row = {
                "number": issue["number"],
                "title": issue["title"],
                "assignees": issue["assignees"],
                "blocked_by": deps,
                "priority": labels.priority_in(" ".join(issue["labels"])),
            }
            for key in ("status", "estimate", "release"):
                if key in issue:
                    row[key] = issue[key]
            print(json.dumps(row, separators=(",", ":")))
        else:
            print(
                "{}\t{}\t{}".format(
                    issue["number"],
                    issue["title"],
                    ",".join(issue["assignees"]),
                )
            )
    return 0


def _search_fields(args):
    """(fields, the raw argument after --json) from `--json FIELDS`.

    The list is optional: a bare `--json` keeps the default pair, so the flag form
    written before fields existed still works.
    """
    i = args.index("--json")
    nxt = args[i + 1] if i + 1 < len(args) else ""
    raw = nxt if nxt and not nxt.startswith("-") else ""
    fields = [f.strip() for f in (raw or SEARCH_DEFAULT_FIELDS).split(",") if f.strip()]
    bad = [f for f in fields if f not in SEARCH_FIELDS]
    if bad:
        errors.die(
            "search --json takes: "
            + ",".join(SEARCH_FIELDS)
            + " (unknown: "
            + ",".join(bad)
            + ")"
        )
    return fields, raw


def _compile(query):
    """The compiled pattern, or a refusal. A bad pattern stops before any transport call."""
    try:
        return re.compile(query, re.IGNORECASE)
    except re.error as exc:
        errors.die(f"bad regex in --query: {exc}")


def cmd_search(args, dry) -> int:
    query = _opt(args, "--query")
    state = _opt(args, "--state", "open")
    match = _opt(args, "--match", "keyword")
    as_json = "--json" in args
    fields, raw_fields = _search_fields(args) if as_json else ([], "")
    _unknown(args, {"--query", query, "--state", state, "--match", match, "--json", raw_fields})
    if not query or not query.strip():
        errors.die("usage: work-queue search --query TEXT [--match keyword|regex]")
    if state not in ("open", "closed", "all"):
        errors.die("--state takes open, closed or all")
    if match not in MATCH_MODES:
        errors.die("--match takes " + " or ".join(MATCH_MODES))
    tracker.get().preflight()

    requested = ",".join(fields) if fields else SEARCH_DEFAULT_FIELDS
    if match == "regex":
        items = tracker.get().search_regex(_compile(query), state, requested)
    elif as_json:
        items = tracker.get().search_raw(query, state, requested)
    else:
        items = tracker.get().search_issues(query, state)
    if items is None:
        errors.envfail("could not search the issues")
    if as_json:
        print(json.dumps(items))
        return 0
    for item in items:
        line = f"#{item.get('number')}\t{item.get('title')}"
        if "labels" in fields:
            line += "\t" + ",".join(item["labels"])
        print(line)
    return 0


def _claim_body(stage, me, harness, session, artefact):
    lines = [f"claim: {me}", "", f"- work: {stage.split(':', 1)[1]}"]
    if artefact:
        lines.append(f"- artefact: {artefact}")
    lines.append(f"- harness: {harness}")
    if session:
        lines.append(f"- session: {session}")
    lines.append("- started: " + datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    lines.append("- host: " + (socket.gethostname().split(".")[0] or "host"))
    return "\n".join(lines)


def _claim_artefact_path(stage, target):
    """The file a reader of the claim should open, or "" while it does not exist."""
    if stage == "agent:build":
        directory = artefacts.plan_dir_for(target)
        if not directory:
            return ""
        return f"{artefacts.display_artefact(directory)}/{artefacts.resolved('plan_index', '00-index.md')}"
    path = artefacts.spec_path_for(target)
    return artefacts.display_artefact(path) if path else ""


def _build_ledger_facts(plan_dir):
    missing = {"isolation": "none", "execution": "none"}
    if not plan_dir:
        return missing
    ledger = Path(artefacts.resolved("sdd", ".ai/sdd")) / Path(plan_dir).name / "progress.md"
    title = f"# SDD ledger — plan: {Path(plan_dir).resolve()}"
    try:
        lines = ledger.read_text().splitlines()
    except OSError:
        return missing
    if not lines or lines[0] != title:
        return missing
    facts = dict(missing)
    for line in lines[1:]:
        if line.startswith("Isolation:"):
            facts["isolation"] = line.split(":", 1)[1].strip() or "none"
        elif line.startswith("Execution:"):
            value = line.split(":", 1)[1].strip()
            if value not in ("executing-plans", "subagent-driven-development"):
                errors.die(
                    f"ledger {ledger}: execution value '{value}' is not "
                    "executing-plans or subagent-driven-development"
                )
            facts["execution"] = value
    return facts


def _claim_artefact(stage, target):
    """The artefact line and the next-skill line for a claimed issue."""
    if stage == "agent:spec":
        path = artefacts.spec_path_for(target)
        if not path:
            art = f"issue #{target} (no spec file yet)"
        else:
            status = artefacts.frontmatter_field(path, "status") or "missing"
            gate = artefacts.frontmatter_field(path, "gate")
            shown = artefacts.display_artefact(path)
            art = f"spec {shown} (status: {status}" + (f", gate: {gate})" if gate else ")")
        nxt = "grill-to-spec (ask the human to run /skill:grill-to-spec) or spec-from-issue"
    elif stage == "agent:plan":
        path = artefacts.spec_path_for(target)
        art = artefacts.display_artefact(path) if path else ""
        nxt = "writing-plans"
    elif stage == "agent:build":
        directory = artefacts.plan_dir_for(target)
        art = artefacts.display_artefact(directory) if directory else ""
        execution = _build_ledger_facts(directory)["execution"]
        nxt = execution if execution != "none" else "executing-plans"
    else:
        art = f"issue #{target}"
        nxt = "triage"
    return art or "none found — see work-queue verify", nxt


def _print_claim(stage, target, art, nxt):
    print(f"claimed #{target}")
    print(f"artefact: {art}")
    if stage == "agent:build":
        facts = _build_ledger_facts(artefacts.plan_dir_for(target))
        print(f"isolation: {facts['isolation']}")
        print(f"execution: {facts['execution']}")
    print(f"next:     {nxt}")


ARTEFACT_LINE = "- artefact: "


def _with_artefact(body, path):
    """The claim body with one artefact line: replaced in place, or inserted after the work line."""
    lines = body.split("\n")
    for i, line in enumerate(lines):
        if line.startswith(ARTEFACT_LINE):
            lines[i] = ARTEFACT_LINE + path
            return "\n".join(lines)
    for i, line in enumerate(lines):
        if line.startswith("- work: "):
            lines.insert(i + 1, ARTEFACT_LINE + path)
            return "\n".join(lines)
    return body + "\n" + ARTEFACT_LINE + path


def _claim_comment(n, me):
    """(id, body) of the newest claim comment by me on #n, or (0, "") when there is none."""
    comments = tracker.get().list_comments(n)
    if comments is None:
        errors.envfail(f"could not read the comments on #{n}")
    mine = []
    for c in comments:
        if not isinstance(c, dict):
            errors.envfail(f"could not read the comments on #{n}")
        if c["user"] != me:
            continue
        if str(c["body"]).startswith("claim: "):
            mine.append(c)
    if not mine:
        return 0, ""
    return mine[-1]["id"], mine[-1]["body"]


def newest_claim_body(bodies):
    """Return the body of the newest claim comment, or "" when there is none."""
    newest = ""
    for text in bodies:
        if text.startswith("claim:"):
            newest = text
    return newest


def _stale_claims():
    """Open issue numbers whose claim is older than the claim TTL.

    An issue with no assignee is skipped. An unreadable or future `- started:`
    value is not stale.
    """
    issues = tracker.get().list_issues(state="open")
    if issues is None:
        errors.envfail("could not list the issues")
    stale = []
    for issue in issues:
        if not issue["assignees"]:
            continue
        bodies = tracker.get().comment_bodies(issue["number"])
        if bodies is None:
            errors.envfail(f"could not read the comments on #{issue['number']}")
        newest = newest_claim_body(bodies)
        started = labels.claim_started(newest)
        age = labels.claim_age_hours(started)
        if age is None:
            continue
        if age > labels.claim_ttl_hours():
            stale.append(issue["number"])
    return stale


def _is_our_claim(first_line, me):
    """True when the claim line is ours, accepting the legacy "claim: <me> <ts> <host>" form."""
    want = f"claim: {me}"
    return first_line == want or first_line.startswith(want + " ")


def _refuse_lost_claim(target, me, newest):
    """Release our assignee and die with the lost-claim refusal."""
    tracker.get().remove_assignee(target, me, dry=False)
    errors.die(f"lost the claim on #{target} to: {newest or 'another runner'}")


def _already_claimed(n, me, rung):
    """True when login `me` already holds issue `n` at `rung`."""
    issue = tracker.get().get_issue(n)
    if issue is None:
        errors.envfail(f"could not read issue #{n}")
    if me not in issue["assignees"]:
        return False
    cid, body = _claim_comment(n, me)
    if not cid:
        return False
    for line in body.split("\n"):
        if line.startswith("- work: "):
            return line[len("- work: "):].strip() == rung
    return False


def _foreign_holder(target, me):
    """Login that holds target, or "" when no different login holds it."""
    issue = tracker.get().get_issue(target)
    if issue is None:
        errors.envfail(f"could not read issue #{target}")
    bodies = tracker.get().comment_bodies(target)
    if bodies is None:
        errors.envfail(f"could not read back the claim on #{target}")
    newest = newest_claim_body(bodies)
    first = newest.split("\n")[0]
    if not first.startswith("claim: "):
        return ""
    holder = first[len("claim: "):].split(" ", 1)[0]
    if holder == me or holder not in issue["assignees"]:
        return ""
    return holder


def cmd_record(args, dry):
    n = _opt(args, "--issue")
    path = _opt(args, "--artefact")
    _unknown(args, {"--issue", n, "--artefact", path})
    if not n or not path:
        errors.die("usage: work-queue record --issue N --artefact PATH")
    tracker.get().preflight()
    current = labels.labels_of(n)
    if current is None:
        errors.envfail(f"could not read the labels of #{n}")
    stage = next((x for x in current.split() if labels.is_queue(x)), "")
    if not stage:
        errors.die(f"#{n} carries no queue label")
    if not Path(path).is_file():
        errors.die(f"no such file: {path}")
    owned = artefacts.frontmatter_field(path, "issue")
    if owned and owned != str(n):
        errors.die(f"{path} names issue {owned}, not #{n}")
    me = tracker.get().login()
    if not me:
        errors.envfail("cannot determine the logged-in account")
    cid, body = _claim_comment(n, me)
    if not cid:
        errors.die(f"no claim comment by {me} on #{n}; run claim first")
    claimed = ""
    for line in body.split("\n"):
        if line.startswith("- work: "):
            claimed = line[len("- work: "):].strip()
            break
    rung = stage.split(":", 1)[1]
    if claimed and claimed != rung:
        errors.die(f"the claim on #{n} is for {claimed}, and the issue is at {stage}")
    stored = artefacts.display_artefact(path)
    new_body = _with_artefact(body, stored)
    tracker.get().update_comment(cid, new_body, dry)
    if dry:
        print(f"would record {stored} on #{n}")
        return 0
    again = tracker.get().get_comment_body(cid)
    if again is None or again.strip() != new_body.strip():
        errors.drift(f"the artefact line did not land on #{n}")
    print(f"recorded {stored} on #{n}")
    return 0


def _resolve_session(own):
    """First non-empty session source: the harness variable, then PI, then OpenCode."""
    for name in (own, "PI_SESSION_ID", "OPENCODE_SESSION_ID"):
        if not name:
            continue
        value = os.environ.get(name, "")
        if value:
            return value
    return ""


def cmd_claim(args, dry):
    from . import cli  # local: cli imports this module at module level

    stage = _opt(args, "--stage")
    want = _opt(args, "--issue")
    harness = _opt(args, "--harness")
    session = _opt(args, "--session")
    if not stage:
        errors.die("usage: work-queue claim --stage <label> [--issue N] [--harness NAME] [--session NAME]")
    if not labels.is_queue(stage):
        errors.die(f"'{stage}' is not a queue label")
    tracker.get().preflight()

    me = tracker.get().login()
    if not me:
        errors.envfail("cannot determine the logged-in account")
    if not harness:
        harness = cli.detect_harness()
    if not session:
        session = _resolve_session(cli.session_variable(harness))

    if want:
        target = want
        current = labels.labels_of(target)
        if current is None:
            errors.envfail(f"could not read the labels of #{target}")
        if not labels.has_label(current, stage):
            errors.die(f"#{target} is not at {stage}")
        if stage in ("agent:spec", "agent:plan"):
            gates.gate_unblocked(target)
    else:
        target = ""
        for row in _frontier_rows(stage):
            if not row["assignees"]:
                target = row["number"]
                break
    labels.ensure_labels(dry)
    if not target:
        print(f"nothing claimable at {stage}")
        return 0

    if stage == "agent:plan":
        plan_spec = artefacts.spec_path_for(target)
        if not plan_spec:
            errors.die(
                f"issue #{target} has no spec file; publish the spec and record a human approval first"
            )
        gate_approval(plan_spec, target)

    if stage == "agent:build":
        plans = artefacts.plan_dirs_for(target)
        if len(plans) > 1:
            errors.die(
                f"issue #{target} names {len(plans)} plan directories: "
                + ", ".join(plans)
            )
        gates.gate_build_claim(target, plans[0] if plans else "")
        _gate_build_approval(target)
        _build_ledger_facts(plans[0] if plans else "")

    rung = stage.split(":", 1)[1]
    if not dry and _already_claimed(target, me, rung):
        # A repeat claim must still win the read-back race: re-read the comment
        # bodies and take the newest claim comment. A foreign claim that landed
        # after ours means another runner now holds the issue, so we release the
        # assignee and refuse with the same lost-claim refusal the post path uses.
        bodies = tracker.get().comment_bodies(target)
        if bodies is None:
            errors.envfail(f"could not read back the claim on #{target}")
        newest = newest_claim_body(bodies)
        if not _is_our_claim(newest.split("\n")[0], me):
            _refuse_lost_claim(target, me, newest)
        art, nxt = _claim_artefact(stage, target)
        _print_claim(stage, target, art, nxt)
        return 0

    if want:
        holder = _foreign_holder(target, me)
        if holder:
            errors.die(f"issue #{target} is already claimed by {holder}")

    body = _claim_body(stage, me, harness, session, _claim_artefact_path(stage, target))

    tracker.get().add_assignee(target, me, dry)
    tracker.get().post_comment(target, body, dry)

    if dry:
        print(f"would claim #{target}")
        return 0

    # The first line is the only part of the comment the race check parses.
    bodies = tracker.get().comment_bodies(target)
    if bodies is None:
        errors.envfail(f"could not read back the claim on #{target}")
    newest = newest_claim_body(bodies)
    first = newest.split("\n")[0]
    if not _is_our_claim(first, me):
        _refuse_lost_claim(target, me, newest)

    art, nxt = _claim_artefact(stage, target)
    _print_claim(stage, target, art, nxt)
    return 0


def _frontier_rows(stage):
    """The same frontier cmd_list prints, as dicts, without printing."""
    issues = tracker.get().list_issues(state="open")
    if issues is None:
        errors.envfail("could not list the issues")
    open_numbers = [i["number"] for i in issues]
    rows = []
    for issue in issues:
        if stage not in issue["labels"]:
            continue
        deps = tracker.get().linked_blockers(issue["number"])
        if deps is None:
            errors.envfail(f"could not read the blockers of #{issue['number']}")
        if [d for d in deps if d in open_numbers]:
            continue
        rows.append(
            {
                "number": issue["number"],
                "title": issue["title"],
                "assignees": issue["assignees"],
                "blocked_by": deps,
            }
        )
    return rows


def _close_out_line(n: int) -> str:
    """The line appended to a spec when it reaches the plan rung."""
    return (
        f"Issue #{n}: once the plan is sealed, run work-queue move --issue {n} "
        f"--to agent:build --plan <plan dir>/00-index.md"
    )


def _ensure_close_out(path: str, n: int) -> str:
    """Append the close-out line to `path` if it is not already there.

    Returns the close-out line. The file is rewritten in place, preserving its
    existing newline style, including CRLF.
    """
    line = _close_out_line(n)
    with open(path, "rb") as handle:
        raw = handle.read()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode()

    # Already present as a whole line: change nothing.
    if any(existing == line for existing in text.split(nl)):
        return line

    lines = text.split(nl) if text != "" else []

    heading_idx = None
    for i, existing in enumerate(lines):
        if existing.strip() == "## Further Notes":
            heading_idx = i
            break

    if heading_idx is None:
        # Append a blank line, the heading, a blank line, and the close-out line.
        if text == "":
            new_text = "## Further Notes" + nl + nl + line + nl
        elif text.endswith(nl):
            new_text = text + nl + "## Further Notes" + nl + nl + line + nl
        else:
            new_text = text + nl + nl + "## Further Notes" + nl + nl + line + nl
        with open(path, "w", newline="") as handle:
            handle.write(new_text)
        return line

    # Find the next level-2 heading after the Further Notes heading.
    next_heading = None
    for j in range(heading_idx + 1, len(lines)):
        if lines[j].startswith("## "):
            next_heading = j
            break
    if next_heading is None:
        next_heading = len(lines)

    # Trim trailing blank lines in the section so the line lands at its end.
    end = next_heading
    while end > heading_idx + 1 and lines[end - 1].strip() == "":
        end -= 1

    insert_at = end
    if insert_at > heading_idx + 1 and lines[insert_at - 1].strip() != "":
        lines.insert(insert_at, "")
        insert_at += 1
    lines.insert(insert_at, line)
    # Keep a blank line before a following heading.
    if next_heading != len(lines) and insert_at + 1 < len(lines) and lines[insert_at + 1].strip() != "":
        lines.insert(insert_at + 1, "")

    new_text = nl.join(lines)
    with open(path, "w", newline="") as handle:
        handle.write(new_text)
    return line


def _normalize_spec_for_duplicate(text: str, n: int) -> str:
    """Strip the close-out artefacts _ensure_close_out adds, for duplicate checks.

    Removes the exact close-out line and an empty trailing ``## Further Notes``
    heading with its surrounding blank lines, and normalizes line endings. Used only
    to decide whether a spec was already published; it is not a general cleaner.
    """
    close_line = _close_out_line(n)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    lines = [ln for ln in lines if ln != close_line]

    # Drop trailing blank lines.
    while lines and lines[-1].strip() == "":
        lines.pop()
    # Drop an empty trailing Further Notes heading.
    while lines and lines[-1].strip() == "## Further Notes":
        lines.pop()
        while lines and lines[-1].strip() == "":
            lines.pop()

    # Collapse runs of three or more blank lines to two.
    collapsed = []
    blank_run = 0
    for ln in lines:
        if ln.strip() == "":
            blank_run += 1
            if blank_run > 2:
                continue
        else:
            blank_run = 0
        collapsed.append(ln)
    return "\n".join(collapsed)


def _normalize_spec_for_sync(text: str, n: int) -> str:
    """Remove only the close-out line and an empty trailing Further Notes heading.

    Line endings are normalized to LF. Blank runs stay as they are.
    Trailing blank lines outside the removed heading stay as they are.
    """
    close_line = _close_out_line(n)
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    ended_with_newline = text.endswith("\n")
    lines = [ln for ln in text.split("\n") if ln != close_line]
    removed_heading = False
    while True:
        end = len(lines)
        while end > 0 and lines[end - 1].strip() == "":
            end -= 1
        if end == 0 or lines[end - 1].strip() != "## Further Notes":
            break
        end -= 1
        while end > 0 and lines[end - 1].strip() == "":
            end -= 1
        lines = lines[:end]
        removed_heading = True
    body = "\n".join(lines)
    if removed_heading and ended_with_newline and body and not body.endswith("\n"):
        body += "\n"
    return body


def _move_budget():
    raw = (os.environ.get("WORK_QUEUE_MOVE_BUDGET_SECONDS") or "").strip()
    if not raw:
        return 120.0
    try:
        value = float(raw)
    except ValueError:
        errors.die("WORK_QUEUE_MOVE_BUDGET_SECONDS must be a number of seconds")
    if not math.isfinite(value) or value < 0:
        errors.die("WORK_QUEUE_MOVE_BUDGET_SECONDS must be a number of seconds")
    return value


def _move_timing_lines(timings):
    for name, seconds in timings:
        print(f"move phase {name}: {seconds:.2f}s", file=sys.stderr)


def _move_budget_check(started, budget, timings, next_phase):
    elapsed = time.monotonic() - started
    if elapsed > budget:
        _move_timing_lines(timings)
        errors.drift(
            f"move budget exceeded: {elapsed:.2f}s over {budget:g}s before phase '{next_phase}'"
        )


def cmd_move(args, dry):
    n = _opt(args, "--issue")
    to = _opt(args, "--to")
    spec = _opt(args, "--spec")
    plan = _opt(args, "--plan")
    reason = _opt(args, "--reason")
    outside_reason = _opt(args, "--outside-reason")
    _unknown(args, {"--issue", n, "--to", to, "--spec", spec, "--plan", plan,
                    "--reason", reason, "--outside-reason", outside_reason})
    if not n or not to:
        errors.die("usage: work-queue move --issue N --to <label>")
    if not labels.is_vocab(to):
        errors.die(f"'{to}' is not in the vocabulary (see: work-queue init --help)")
    tracker.get().preflight()
    started = time.monotonic()
    budget = _move_budget()
    timings = []
    phase_start = started

    snapshot = tracker.get().get_issue(n)
    if snapshot is None:
        errors.envfail(f"could not read #{n}")

    # One precondition for every rung, separate from the evidence each rung demands.
    if to.startswith("agent:"):
        gates.gate_answered(n, issue=snapshot)
        gates.gate_kind(n, issue=snapshot)
        gates.gate_priority(n, issue=snapshot)

    if to == "agent:spec":
        gates.gate_scope(n, issue=snapshot)
        gates.gate_unblocked(n)
    elif to == "agent:plan":
        gates.gate_spec(spec, n, outside_reason)
        gates.gate_unblocked(n)
        gate_approval(spec, n)
    elif to == "agent:build":
        gates.gate_plan(plan, n)
        _gate_build_approval(n)
    elif to.startswith("human:"):
        if not reason:
            errors.die(f"--reason is required to move to {to}")

    now = time.monotonic()
    timings.append(("gates", now - phase_start))
    phase_start = now
    _move_budget_check(started, budget, timings, "labels")

    if labels.is_queue(to):
        labels.apply_queue_label(n, to, dry, known_labels=snapshot["labels"])
        now = time.monotonic()
        timings.append(("labels", now - phase_start))
        phase_start = now
        _move_budget_check(started, budget, timings, "assignees")
        labels.clear_assignees(n, dry, assignees=snapshot["assignees"])
        if reason:
            tracker.get().post_comment(n, f"Moved to {to}: {reason}", dry)
        now = time.monotonic()
        timings.append(("assignees", now - phase_start))
    else:
        labels.ensure_labels(dry)
        labels.add_label(n, to, dry)
        now = time.monotonic()
        timings.append(("labels", now - phase_start))
        print(f"#{n} → {to}")
    if to == "agent:plan" and spec and not dry:
        _ensure_close_out(spec, int(n))
    _move_timing_lines(timings)
    print(f"move total: {time.monotonic() - started:.2f}s", file=sys.stderr)
    return 0


def _rejection_body(topic, revision, reason):
    return (
        f"{gates.SPEC_REJECT_MARK} topic={topic} rev={revision} -->\n"
        f"Spec revision {revision} rejected: {reason}.\n"
        f"Spec: {topic} at rev {revision}. The previous plan no longer applies.\n"
        "> *This was generated by AI during spec revision.*"
    )


def cmd_revise_spec(args, dry):
    n = _opt(args, "--issue")
    path = _opt(args, "--spec")
    reason = _opt(args, "--reason")
    _unknown(args, {"--issue", n, "--spec", path, "--reason", reason})
    if not n or not n.isdigit() or not path or not reason:
        errors.die("usage: work-queue revise-spec --issue N --spec PATH --reason TEXT")
    reason = " ".join(reason.split())
    tracker.get().preflight()
    if not Path(path).is_file():
        errors.die(f"no such spec file: {path}")
    gates.gate_spec_location(path)
    if not reason:
        errors.die("--reason is required and must not be empty")
    topic = artefacts.frontmatter_field(path, "topic")
    if not topic:
        errors.die(f"spec has no 'topic': {path}")
    owned = artefacts.frontmatter_field(path, "issue")
    if owned != n:
        errors.die(f"{path} names issue {owned or 'none'}, not #{n}")
    status = artefacts.frontmatter_field(path, "status")
    gate = artefacts.frontmatter_field(path, "gate")
    rejection = "failed — rejected by human: " + reason
    already_marked = status == "draft" and gate == rejection
    if not already_marked:
        if status == "draft" and gate.startswith("failed — rejected by human:"):
            errors.die(f"spec already records 'gate: {gate}': {path}")
        if status != "ready":
            errors.die(f"spec status is '{status or 'missing'}', not 'ready': {path}")
        if not gates.gate_passed(path):
            if gate.startswith("failed"):
                errors.die(f"spec records 'gate: {gate}': {path}")
            errors.die(f"spec has no gate verdict: {path}")
    gates.gate_kind(n)
    gates.gate_priority(n)
    gates.gate_answered(n)
    gates.gate_scope(n, projected_status="draft", announce=False)
    gates.gate_unblocked(n)
    revision = artefacts.frontmatter_field(path, "revision") or "1"
    body = _rejection_body(topic, revision, reason)
    bodies = tracker.get().comment_bodies(n)
    if bodies is None:
        errors.envfail(f"could not read the comments of #{n}")
    need_file = not already_marked or bool(artefacts.frontmatter_field(path, "approved"))
    need_comment = not any(str(text).strip() == body.strip() for text in bodies)
    current = labels.labels_of(n)
    if current is None:
        errors.envfail(f"could not read the labels of #{n}")
    has_spec = labels.has_label(current, "agent:spec")
    stray_queue = [
        name
        for name in labels.vocab_names()
        if labels.is_queue(name) and name != "agent:spec" and labels.has_label(current, name)
    ]
    need_move = not has_spec
    need_label_cleanup = has_spec and bool(stray_queue)
    retry = f'Retry: work-queue revise-spec --issue {n} --spec {path} --reason "{reason}"'
    if dry:
        if need_file:
            print(f"would: mark {path} with gate: {rejection}")
        else:
            print(f"already: {path} is marked rejected")
        if need_comment:
            print(f"would: post rejection comment on #{n}")
        else:
            print(f"already: rejection comment on #{n}")
        if need_move:
            print(f"would: move #{n} to agent:spec and clear the assignee")
        elif need_label_cleanup:
            print(f"would: clear stray queue labels on #{n}")
        else:
            print(f"already: #{n} at agent:spec")
        return 0

    def _revise_drift(msg):
        errors.drift(f"{msg}. {retry}")

    def _retry_line():
        print(retry, file=sys.stderr)

    if need_file:
        try:
            artefacts.set_frontmatter_fields(path, {"status": "draft", "gate": rejection, "approved": None})
        except (OSError, ValueError) as e:
            _revise_drift(f"could not write {path}: {e}")
        if artefacts.frontmatter_field(path, "status") != "draft" or artefacts.frontmatter_field(path, "gate") != rejection:
            _revise_drift(f"spec rejection did not land in {path}")
        if artefacts.frontmatter_field(path, "approved"):
            _revise_drift(f"approved field still in {path}")
    if need_comment:
        try:
            _post_comment(n, body, gates.SPEC_REJECT_MARK, False)
        except SystemExit as e:
            if e.code == 3:
                _retry_line()
            raise
    if need_move:
        try:
            labels.apply_queue_label(n, "agent:spec", False)
            labels.clear_assignees(n, False)
        except SystemExit as e:
            if e.code == 3:
                _retry_line()
            raise
        assignees = labels.assignees_of(n)
        if assignees is None:
            _revise_drift(f"could not read back the assignees of #{n}")
        if assignees:
            _revise_drift(f"#{n} still carries an assignee after revision")
    elif need_label_cleanup:
        try:
            for name in stray_queue:
                labels.remove_label(n, name, False)
        except SystemExit as e:
            if e.code == 3:
                _retry_line()
            raise
    print(f"spec: {path}")
    print(f"gate: {rejection}")
    print("comment: posted" if need_comment else "comment: already present")
    print("route: agent:spec")
    return 0


def slug_of(title):
    import re as _re

    text = _re.sub(r"^(bug|idea|scope|spec|intent):\s*", "", title or "")
    text = text.lower()
    text = _re.sub(r"[^a-z0-9]+", "-", text)
    return text.strip("-")


def _humanized_title(topic):
    text = " ".join((topic or "").replace("-", " ").replace("_", " ").split())
    if not text:
        return ""
    return text[0].upper() + text[1:]


def append_rejection(citation, slug, note, dry):
    path = Path(artefacts.resolved("out-of-scope", ".ai/out-of-scope")) / f"{slug}.md"
    if dry:
        print(f"would: write {path}")
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    today = date.today().isoformat()
    if not path.exists():
        path.write_text(
            f"# {slug}\n\n## Decision\nRejected on {today}, from {citation}. {note}\n\n## Issues\n"
        )
    with path.open("a") as handle:
        handle.write(f"- {citation}: {today}, {note}\n")
    print(f"recorded in {path}")
    return path


def record_rejection(n, slug, note, dry):
    return append_rejection(f"#{n}", slug, note, dry)


def _never_entries(text):
    entries = []
    in_scope = False
    for lineno, line in enumerate(text.splitlines(), 1):
        stripped = line.strip()
        if re.match(r"##\s+", stripped):
            in_scope = stripped == "## Out of Scope"
            continue
        if not in_scope:
            continue
        bullet = stripped[2:] if stripped.startswith("- ") else ""
        id_match = re.match(r"OOS-[0-9]+:\s+", bullet)
        if id_match:
            bullet = bullet[id_match.end():].strip()
            if not bullet.startswith("never:"):
                continue
        elif bullet.startswith("never:"):
            errors.die(f"malformed never: bullet at line {lineno}: needs 'OOS-<n>: never: <concept> — <reason>' with both sides filled")
        else:
            continue
        rest = bullet[len("never:"):]
        concept, sep, reason = rest.partition(" — ")
        concept = concept.strip()
        reason = reason.strip()
        if not sep or not concept or not reason or not slug_of(concept):
            errors.die(f"malformed never: bullet at line {lineno}: needs 'OOS-<n>: never: <concept> — <reason>' with both sides filled")
        entries.append((concept, reason))
    return entries


def cmd_record_out_of_scope(args, dry):
    spec = _opt(args, "--spec")
    if not spec:
        errors.die("usage: work-queue record-out-of-scope --spec F")
    _unknown(args, {"--spec", spec})
    path = Path(spec)
    if not path.is_file():
        errors.die(f"no such spec file: {spec}")
    issue = artefacts.frontmatter_field(path, "issue")
    citation = f"#{issue}" if issue.isdigit() and int(issue) > 0 else path.name
    for concept, reason in _never_entries(path.read_text()):
        slug = slug_of(concept)
        target = Path(artefacts.resolved("out-of-scope", ".ai/out-of-scope")) / f"{slug}.md"
        if target.is_file() and any(
            line.startswith(f"- {citation}:") and line.rstrip().endswith(reason)
            for line in target.read_text().splitlines()
        ):
            print(f"already recorded in {target}")
            continue
        append_rejection(citation, slug, reason, dry)
    return 0


def _done_evidence(n, pr, branch, base):
    """Prove the planned work landed, or refuse the close before any write.
    A done close on a planned item says the work shipped, so the caller names the
    merged pull request or the branch provably on the base. Failed read: exit 2.
    Read that shows unlanded work: exit 1, naming the remedy.
    """
    if base and not branch:
        errors.die("--base only applies together with --branch")
    if pr:
        view = tracker.get().pr_view(pr)
        if view is None:
            errors.envfail(f"could not read pull request #{pr}")
        if branch and view["head"] != branch:
            errors.die(
                f"pull request #{pr} is from '{view['head']}', not '{branch}'; "
                "pass the branch the PR actually carries"
            )
        if view["state"] != "merged":
            errors.die(
                f"pull request #{pr} is {view['state']}; a done close needs a merged PR, "
                "or a local merge named with --branch"
            )
        return
    if branch:
        target = base or tracker.get().default_branch()
        if not target:
            errors.envfail("could not read the default branch; pass --base <name> explicitly")
        landed, detail = artefacts.branch_on_base(branch, target)
        if not landed:
            errors.die(
                f"branch '{branch}' is not on '{target}' ({detail}); merge locally or merge "
                "the pull request first, then close with --branch or --pr"
            )
        return
    errors.die(
        f"#{n} has a plan; a done close needs landing evidence: "
        "--pr <n> for a merged pull request, or --branch <name> for a local merge"
    )


def _child_state(n):
    issue = tracker.get().get_issue(n)
    if issue is None:
        errors.envfail(f"could not read #{n}")
    return issue["state"]


def _containment_plan(n):
    """Read containment edges and plan the close walk for `n`.

    Returns (cascade, left_open). Refuses exit 1 on an open child. A failed
    read exits 2. left_open is a planned parent that stops the walk, or 0.
    """
    n = int(n)
    children = tracker.get().linked_children(n)
    if children is None:
        errors.envfail(f"could not read the children of #{n}")
    open_children = [c for c in children if _child_state(c) == "open"]
    if open_children:
        names = ", ".join(f"#{c}" for c in open_children)
        errors.die(f"#{n} has open children: {names}")
    cascade = []
    closed = {n}
    seen = {n}
    current = n
    while True:
        parent = tracker.get().linked_parent(current)
        if parent is None:
            errors.envfail(f"could not read the parent of #{current}")
        if parent == 0 or parent in seen:
            return cascade, 0
        seen.add(parent)
        issue = tracker.get().get_issue(parent)
        if issue is None:
            errors.envfail(f"could not read #{parent}")
        if issue["state"] != "open":
            return cascade, 0
        kids = tracker.get().linked_children(parent)
        if kids is None:
            errors.envfail(f"could not read the children of #{parent}")
        # Check a plan before the sibling guard so a planned parent is still named.
        if artefacts.plan_dir_for(parent):
            return cascade, parent
        if any(c not in closed and _child_state(c) == "open" for c in kids):
            return cascade, 0
        cascade.append(parent)
        closed.add(parent)
        current = parent


def _apply_close(n, reason, body, dry, snapshot):
    current, assignees = snapshot
    tracker.get().post_comment(n, body, dry)
    tracker.get().close_issue(n, reason, dry)
    labels.clear_assignees(n, dry, assignees=assignees)

    known = current.split()
    remove = [
        name for name in labels.vocab_names()
        if labels.is_queue(name) and name in known
    ]
    add = []
    if reason == "deferred":
        labels.ensure_labels(dry)
        add = ["deferred"]
    elif "deferred" in known:
        remove.append("deferred")
    labels.swap_labels(n, add, remove, dry, known_labels=known)


def cmd_close(args, dry):
    n = _opt(args, "--issue")
    reason = _opt(args, "--reason")
    note = _opt(args, "--note")
    of = _opt(args, "--of")
    concept = _opt(args, "--concept")
    if not n:
        errors.die("--issue N is required")
    if not n.isdigit():
        errors.die("--issue N must be a number")
    if reason not in ("done", "wontfix", "dup", "deferred"):
        errors.die("--reason must be done, wontfix, dup or deferred")
    tracker.get().preflight()

    pr = _opt(args, "--pr")
    branch = _opt(args, "--branch")
    base = _opt(args, "--base")
    _unknown(args, {"--issue", n, "--reason", reason, "--note", note, "--of", of,
                    "--concept", concept, "--pr", pr, "--branch", branch, "--base", base})
    gated = reason == "done" and bool(artefacts.plan_dir_for(n))
    if (pr or branch or base) and not gated:
        errors.die("--pr, --branch, and --base only apply to a planned issue closing as done")
    if gated:
        _done_evidence(n, pr, branch, base)

    cascade, left_open = _containment_plan(n)

    # Read labels and assignees for the target and every cascade parent before
    # the first write. A failed read exits 2 with nothing written, including
    # the wontfix rejection file.
    snapshots = {}
    for x in [n] + cascade:
        current = labels.labels_of(x)
        if current is None:
            errors.envfail(f"could not read the labels of #{x}")
        assignees = labels.assignees_of(x)
        if assignees is None:
            errors.envfail(f"could not read the assignees of #{x}")
        snapshots[x] = (current, assignees)

    folded = reason
    if reason == "dup" and of:
        folded = f"dup of #{of}"
    elif note:
        folded = f"{reason}: {note}"
    body = f"Closing: {folded}"

    if reason == "wontfix":
        title = None
        if not concept:
            read = tracker.get().get_issue(n)
            if read is None:
                errors.envfail(f"could not read the title of #{n}")
            title = read["title"]
        slug = concept or slug_of(title)
        if not slug:
            errors.die(f"could not derive a concept name for #{n}, pass --concept SLUG")
        record_rejection(n, slug, note or "no reason given", dry)
        body += f"\n- recorded in {Path(artefacts.resolved('out-of-scope', '.ai/out-of-scope'), slug + '.md').as_posix()}"

    _apply_close(n, reason, body, dry, snapshots[n])
    print(f"#{n} closed ({reason})")
    for p in cascade:
        _apply_close(p, "done", "Closing: done\n- all child issues are closed", dry, snapshots[p])
        print(f"#{p} closed (done, all children closed)")
    if left_open:
        print(f"#{left_open} left open: it has a plan and needs landing evidence")
    return 0


def cmd_reopen(args, dry):
    n = _opt(args, "--issue")
    reason = _opt(args, "--reason")
    if not n:
        errors.die("--issue N is required")
    if not reason:
        errors.die("--reason TEXT is required")
    tracker.get().preflight()
    tracker.get().reopen_issue(n, dry)
    labels.remove_label(n, "deferred", dry)
    labels.apply_queue_label(n, "human:triage", dry)
    tracker.get().post_comment(n, f"Reopened: {reason}", dry)
    labels.clear_assignees(n, dry)
    return 0


def cmd_park(args, dry):
    n = _opt(args, "--issue")
    to = _opt(args, "--to")
    reason = _opt(args, "--reason")
    if not n:
        errors.die("--issue N is required")
    if to not in PARK_TARGETS:
        errors.die("--to must be one of: " + " ".join(PARK_TARGETS))
    if not reason:
        errors.die("--reason TEXT is required")
    tracker.get().preflight()
    tracker.get().post_comment(n, f"Parked at {to}: {reason}", dry)
    labels.apply_queue_label(n, to, dry)
    labels.clear_assignees(n, dry)
    return 0


def cmd_release(args, dry):
    issue = _opt(args, "--issue")
    stale = "--stale" in args
    reason = _opt(args, "--reason")
    _unknown(args, {"--issue", issue, "--stale", "--reason", reason})
    if not reason:
        errors.die("usage: work-queue release (--issue N | --stale) --reason TEXT")
    if bool(issue) == stale:
        errors.die("usage: work-queue release (--issue N | --stale) --reason TEXT")
    tracker.get().preflight()
    targets = [issue] if issue else _stale_claims()
    released = 0
    for n in targets:
        current = labels.labels_of(n)
        if current is None:
            errors.envfail(f"could not read the labels of #{n}")
        rung = next((x for x in current.split() if labels.is_queue(x)), "")
        if not rung:
            errors.die(f"#{n} carries no queue label")
        assignees = labels.assignees_of(n)
        if assignees is None:
            errors.envfail(f"could not read the assignees of #{n}")
        if not assignees:
            errors.die(f"#{n} has no assignee to release")
        labels.clear_assignees(n, dry)
        tracker.get().post_comment(n, f"Released from {rung}: {reason}", dry)
        if dry:
            print(f"would release #{n}")
            released += 1
            continue
        again = labels.assignees_of(n)
        if again is None:
            errors.drift(f"could not read back the assignees of #{n}")
        if again:
            errors.drift(f"#{n} still carries an assignee after release")
        print(f"#{n} released from {rung}")
        released += 1
    if not released:
        print("nothing to release")
    return 0


def cmd_kind(args, dry):
    n = _opt(args, "--issue")
    to = _opt(args, "--to")
    if not n:
        errors.die("--issue N is required")
    if to != labels.CONTAINER_KIND and not labels.is_item_kind(to):
        errors.die("--to must be one of: " + " ".join(labels.ITEM_KINDS + (labels.CONTAINER_KIND,)))
    tracker.get().preflight()
    labels.ensure_labels(dry)
    current = labels.labels_of(n)
    if current is None:
        errors.envfail(f"could not read the labels of #{n}")
    # The axis holds one value, so the previous answer is removed rather than stacked.
    # Swapping out the old container kind is the retag path for an open parent.
    known = current.split()
    remove = [
        name for name in labels.ITEM_KINDS + (labels.CONTAINER_KIND, labels.OLD_CONTAINER_KIND)
        if name != to and name in known
    ]
    labels.swap_labels(n, [to], remove, dry, known_labels=known)
    print(f"#{n} kind: {to.split(':', 1)[1]}")
    return 0


def cmd_priority(args, dry):
    n = _opt(args, "--issue")
    to = _opt(args, "--to")
    if not n:
        errors.die("--issue N is required")
    if not labels.is_priority(to):
        errors.die("--to must be one of: " + " ".join(labels.PRIORITIES))
    tracker.get().preflight()
    labels.ensure_labels(dry)
    current = labels.labels_of(n)
    if current is None:
        errors.envfail(f"could not read the labels of #{n}")
    # Single value, so the previous answer is removed rather than stacked.
    known = current.split()
    remove = [name for name in labels.PRIORITIES if name != to and name in known]
    labels.swap_labels(n, [to], remove, dry, known_labels=known)
    print(f"#{n} priority: {to.split(':', 1)[1]}")
    return 0


def cmd_link(args, dry):
    n = _opt(args, "--issue")
    blocking = _opt(args, "--blocked-by")
    parent = _opt(args, "--parent")
    _unknown(args, {"--issue", n, "--blocked-by", blocking, "--parent", parent})
    if not n or bool(blocking) == bool(parent):
        errors.die("usage: work-queue link --issue N (--blocked-by M | --parent M)")
    if not n.isdigit() or not (blocking or parent).isdigit():
        errors.die("--issue, --blocked-by and --parent take issue numbers")
    if n == (blocking or parent):
        errors.die("an issue cannot link to itself")
    tracker.get().preflight()
    if parent:
        tracker.get().link_parent(n, parent, dry)
        if dry:
            print(f"would link #{n} as a child of #{parent}", file=sys.stderr)
            return 0
        print(f"#{n} child of #{parent}")
        return 0
    tracker.get().link_dependency(n, blocking, dry)
    if dry:
        print(f"would link #{n} blocked by #{blocking}", file=sys.stderr)
        return 0
    print(f"#{n} blocked by #{blocking}")
    return 0


def promote_file(path, n):
    """Record the promotion in the capture file itself, so it cannot be drained twice."""
    p = Path(path)
    lines = p.read_text().splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return
    out = ["---\n", f"status: promoted\n", f"issue: {n}\n"]
    for line in lines[1:]:
        if line.strip() == "---":
            out.append(line)
            break
        if line.startswith("status:") or line.startswith("issue:"):
            continue
        out.append(line)
    rest_start = len(out)
    out += lines[rest_start:]
    p.write_text("".join(out))


def _body_text(path: str) -> str:
    file_path = Path(path)
    if not file_path.is_file():
        errors.die("no such file: " + path)
    text = file_path.read_text()
    if not text.strip():
        errors.die("body file is empty: " + path)
    return text


def _post_comment(issue: str, body_text: str, marker_prefix: str, dry: bool) -> None:
    if marker_prefix:
        lines = body_text.splitlines()
        first = next((i for i, line in enumerate(lines) if line.strip()), None)
        if first is None or not lines[first].startswith(marker_prefix):
            errors.die(f"first line must be the marker: {marker_prefix}")
        if not "\n".join(lines[first + 1 :]).strip():
            errors.die("a marker with no text under it renders as a blank comment")
        if marker_prefix == gates.TRIAGE_MARK and gates.comment_count(issue, marker_prefix) > 0:
            errors.die(f"#{issue} already carries a triage marker")

    tracker.get().post_comment(issue, body_text, dry)
    if dry:
        return

    bodies = tracker.get().comment_bodies(issue)
    if bodies is None or not bodies:
        errors.drift(f"the comment did not land on #{issue}")
        return
    posted = bodies[-1]
    if posted.strip() != body_text.strip():
        errors.drift(f"the comment did not land on #{issue}")


def cmd_comment(args, dry) -> int:
    issue = _opt(args, "--issue")
    path = _opt(args, "--body-file")
    marker = _opt(args, "--marker")
    has_marker = "--marker" in args
    _unknown(args, {"--issue", issue, "--body-file", path, "--marker", marker})
    if has_marker and marker not in ("spec", "triage"):
        errors.die("--marker takes spec or triage")
    if not issue or not path:
        errors.die("usage: work-queue comment --issue N --body-file F")
    tracker.get().preflight()
    text = _body_text(path)
    marker_prefix = {
        "spec": gates.SPEC_MARK,
        "triage": gates.TRIAGE_MARK,
    }.get(marker, "")
    _post_comment(issue, text, marker_prefix, dry)
    if not dry:
        print(f"commented on #{issue}")
    return 0


def _chronicle_details(step, raw_details):
    """Validate --detail values against the closed step set. Returns ordered (key, value) pairs."""
    details = []
    seen = set()
    for raw in raw_details:
        key, sep, value = raw.partition("=")
        if not sep or not key or not value:
            errors.die(f"bad --detail '{raw}': use key=value with a non-empty value")
        if key in seen:
            errors.die(f"repeated --detail key: {key}")
        seen.add(key)
        details.append((key, value))
    values = dict(details)
    if step == "revalidate":
        for required in ("class", "base"):
            if required not in values:
                errors.die(f"step revalidate requires --detail {required}=...")
        klass = values["class"]
        if klass not in ("clean", "unverified", "mechanical"):
            errors.die(f"class must be clean, unverified, or mechanical: {klass}")
        if klass == "mechanical":
            for required in ("new-base", "sync"):
                if required not in values:
                    errors.die(f"class mechanical also requires --detail {required}=...")
            allowed = {"class", "base", "new-base", "sync"}
        else:
            allowed = {"class", "base"}
        for key in values:
            if key not in allowed:
                errors.die(f"step revalidate with class {klass} refuses --detail {key}=...")
        if klass == "mechanical" and values["sync"] not in ("comment", "body", "failed"):
            errors.die(f"sync must be comment, body, or failed: {values['sync']}")
    elif step == "plan-sealed":
        for required in ("plan", "seal"):
            if required not in values:
                errors.die(f"step plan-sealed requires --detail {required}=...")
        for key in values:
            if key not in ("plan", "seal"):
                errors.die(f"step plan-sealed refuses --detail {key}=...")
        if values["seal"] != "verified":
            errors.die(f"seal takes only verified: {values['seal']}")
    else:
        errors.die(f"unknown step: {step}; use revalidate or plan-sealed")
    return details


def cmd_chronicle(args, dry) -> int:
    n = None
    step = None
    raw_details = []
    i = 0
    while i < len(args):
        flag = args[i]
        if flag not in ("--issue", "--step", "--detail"):
            errors.die(f"unknown option: {flag}")
        if i + 1 >= len(args):
            errors.die(f"{flag} needs a value")
        value = args[i + 1]
        if flag == "--issue":
            n = value
        elif flag == "--step":
            step = value
        else:
            raw_details.append(value)
        i += 2
    if not n or not step:
        errors.die("usage: work-queue chronicle --issue N --step revalidate|plan-sealed --detail key=value")
    tracker.get().preflight()
    current = labels.labels_of(n)
    if current is None:
        errors.envfail(f"could not read the labels of #{n}")
    bodies = tracker.get().comment_bodies(n)
    if bodies is None:
        errors.envfail(f"could not read the comments on #{n}")
    newest = newest_claim_body(bodies)
    first_line = newest.split("\n")[0] if newest else ""
    prefix = f"the newest claim on #{n} is '{first_line}'; " if first_line else ""
    stage = next((x for x in current.split() if labels.is_queue(x)), "")
    if not stage:
        errors.die(f"{prefix}#{n} carries no queue label")
    me = tracker.get().login()
    if not me:
        errors.envfail("cannot determine the logged-in account")
    assignees = labels.assignees_of(n)
    if assignees is None:
        errors.envfail(f"could not read the assignees of #{n}")
    if me not in assignees:
        errors.die(f"{prefix}{me} is not an assignee of #{n}")
    if not _is_our_claim(first_line, me):
        if first_line:
            errors.die(f"the newest claim on #{n} is '{first_line}'; {me} does not hold the claim")
        errors.die(f"no claim comment by {me} on #{n}; run claim first")
    _cid, body = _claim_comment(n, me)
    if not _cid:
        errors.die(f"{prefix}no claim comment by {me} on #{n}; run claim first")
    claimed = ""
    for line in body.split("\n"):
        if line.startswith("- work: "):
            claimed = line[len("- work: "):].strip()
            break
    rung = stage.split(":", 1)[1]
    if claimed != rung:
        errors.die(f"{prefix}the claim on #{n} is for {claimed or 'no rung'}, and the issue is at {stage}")
    details = _chronicle_details(step, raw_details)
    if step == "plan-sealed":
        details = [
            (key, artefacts.display_artefact(value) if key == "plan" else value)
            for key, value in details
        ]
    lines = [f"<!-- chronology: step={step} issue={n} -->"]
    lines += [f"{key}: {value}" for key, value in details]
    claim_lines = body.split("\n")
    lines.append(claim_lines[0])
    for line in claim_lines[1:]:
        if line.startswith(("- work: ", "- harness: ", "- session: ", "- host: ", "- started: ")):
            lines.append(line)
    entry = "\n".join(lines)
    size = len(entry.encode())
    if size > 65536:
        errors.die(f"chronology entry is {size} bytes; the limit is 65536 bytes: #{n}")
    if entry in bodies:
        print(f"already chronicled #{n}")
        return 0
    if dry:
        print(f"would: chronicle #{n} step={step}")
        return 0
    _post_comment(n, entry, gates.CHRONOLOGY_MARK, False)
    print(f"chronicled #{n}")
    return 0


def cmd_edit_body(args, dry) -> int:
    issue = _opt(args, "--issue")
    path = _opt(args, "--body-file")
    _unknown(args, {"--issue", issue, "--body-file", path})
    if not issue or not path:
        errors.die("usage: work-queue edit-body --issue N --body-file F")
    text = _body_text(path)
    heading = artefacts.first_heading(text)
    if not heading:
        errors.die("body has no heading: " + path)
    tracker.get().preflight()
    tracker.get().set_body(issue, text, dry)
    if dry:
        return 0
    read = tracker.get().get_issue(issue)
    readback = read["body"] if read is not None else None
    if readback is None or heading not in readback:
        errors.drift(f"the body of #{issue} does not carry: {heading}")
    print(f"edited #{issue}")
    return 0


def _marked_text(topic, body):
    return f"{gates.SPEC_MARK} {topic} -->\n\n" + body


def _marked_spec(path, outside_reason):
    """Build the marked spec text for `path`, or say why it cannot be built.

    Returns (issue, spec_in, marked, problem). The problem string is empty
    when the inputs pass. The checks and refusal texts are the ones
    `sync-spec` has always used, in the same order.
    """
    issue = ""
    spec_in = ""
    marked = ""
    problem = gates.location_problem(path, outside_reason)
    if problem:
        return issue, spec_in, marked, problem
    if outside_reason:
        gates.gate_spec_location(path, outside_reason)
    if not Path(path).is_file():
        return issue, spec_in, marked, f"no such spec file: {path}"
    issue = artefacts.frontmatter_field(path, "issue")
    if not issue or issue in ("0", "none"):
        return issue, spec_in, marked, f"spec at {path} names no issue; sync needs an issue: field"
    if not issue.isdigit():
        return issue, spec_in, marked, f"spec issue field is not a number: {issue}"
    spec_in = artefacts.frontmatter_field(path, "spec_in")
    if spec_in not in ("body", "comment"):
        return issue, spec_in, marked, f"spec at {path} is not published in an issue body or comment (spec_in: {spec_in or 'missing'})"
    topic = artefacts.frontmatter_field(path, "topic")
    if not topic:
        return issue, spec_in, marked, f"spec has no 'topic': {path}"
    body = _normalize_spec_for_sync(artefacts.body_without_frontmatter(path), int(issue))
    if not artefacts.first_heading(body):
        return issue, spec_in, marked, f"spec body has no heading: {path}"
    marked = _marked_text(topic, body)
    if len(marked.encode()) > 65536:
        return issue, spec_in, marked, f"marked spec is {len(marked.encode())} bytes; the limit is 65536 bytes: {path}"
    return issue, spec_in, marked, ""


def _spec_sync_hash(text, issue):
    """SHA-256 over the UTF-8 bytes of the normalized text for one side."""
    canonical = _normalize_spec_for_sync(text, int(issue))
    return hashlib.sha256(canonical.encode()).hexdigest()


APPROVE_RE = re.compile(
    r"^<!-- approve: rev=(\S+) spec=(\S+) sha256:([0-9a-f]{64}) by=(\S+) topic=(.+?) -->$"
)


def _approval_hash(text, n, collapse=True):
    canon = _normalize_spec_for_sync(text, int(n))
    if collapse:
        canon = re.sub(r"\n{3,}", "\n\n", canon)
    lines = canon.split("\n")
    cut = None
    for idx, line in enumerate(lines):
        if line.strip() == "## Revisions":
            cut = idx
    if cut is not None and not any(ln.startswith("## ") for ln in lines[cut + 1:]):
        lines = lines[:cut]
    while lines and lines[-1].strip() == "":
        lines.pop()
    body = "\n".join(lines)
    if body:
        body += "\n"
    return hashlib.sha256(body.encode()).hexdigest()


def _is_bot_login(login):
    checker = getattr(tracker.get(), "is_bot_login", None)
    return bool(checker and checker(login))


def _published_spec_text(n):
    bodies = tracker.get().comment_bodies(n)
    if bodies is None:
        errors.envfail(f"could not read the comments of #{n}")
    newest = ""
    for text in bodies:
        if str(text).startswith(gates.SPEC_MARK):
            newest = str(text)
    if newest:
        return newest
    issue = tracker.get().get_issue(n)
    if issue is None:
        errors.envfail(f"could not read #{n}")
    body = issue.get("body") or ""
    return body if body.lstrip().startswith(gates.SPEC_MARK) else ""


def _approval_hash_forms(text, n):
    return {
        _approval_hash(text, n),
        _approval_hash(text, n, collapse=False),
        _spec_sync_hash(text, n),
    }


def approval_state(path, n):
    topic = artefacts.frontmatter_field(path, "topic")
    revision = artefacts.frontmatter_field(path, "revision") or "1"
    published = _published_spec_text(n)
    if not published:
        return False, "no published spec text"
    bodies = tracker.get().comment_bodies(n)
    if bodies is None:
        errors.envfail(f"could not read the comments of #{n}")
    newest = ""
    for text in bodies:
        if str(text).startswith(gates.APPROVE_MARK):
            newest = str(text)
    if not newest:
        return False, "no approval marker"
    lines = newest.splitlines()
    first = lines[0] if lines else ""
    match = APPROVE_RE.match(first)
    if not match:
        return False, "the newest approval marker is unreadable"
    rev, _spec_name, sha, by, marker_topic = match.groups()
    if rev != revision:
        return False, f"approval marker rev={rev} does not match revision {revision} for #{n}"
    if marker_topic != topic:
        return False, f"approval marker topic={marker_topic} does not match topic {topic} for #{n}"
    if sha not in _approval_hash_forms(published, n):
        return False, f"approval marker sha256:{sha} does not match the published spec text for #{n}"
    local_marked = f"{gates.SPEC_MARK} {topic} -->\n\n" + artefacts.body_without_frontmatter(path)
    if sha not in _approval_hash_forms(local_marked, n):
        return False, f"approval marker sha256:{sha} does not match the local spec text for #{n}"
    if not by:
        return False, "approval marker names no approver"
    if _is_bot_login(by):
        return False, f"approval marker by={by} is a bot login"
    return True, f"approved by {by} at rev={rev} sha256:{sha}"


def approval_login(n):
    """The by login of the newest approval marker on #n, or "" when none parses."""
    bodies = tracker.get().comment_bodies(n)
    if bodies is None:
        errors.envfail(f"could not read the comments of #{n}")
    newest = ""
    for text in bodies:
        if str(text).startswith(gates.APPROVE_MARK):
            newest = str(text)
    if not newest:
        return ""
    lines = newest.splitlines()
    match = APPROVE_RE.match(lines[0] if lines else "")
    return match.group(4) if match else ""


def _gate_build_approval(n):
    path = artefacts.spec_path_for(n)
    if not path:
        errors.die(f"issue #{n} has no spec file; recover the spec first: work-queue recover-spec --issue {n}")
    ok, detail = approval_state(path, n)
    if not ok:
        errors.die(
            f"{detail}; move the issue to human:approve first: "
            f"work-queue move --issue {n} --to human:approve --reason \"approval needed\", "
            f"then run: work-queue approve-spec --issue {n} --spec {path}"
        )


def gate_approval(path, n):
    ok, detail = approval_state(path, n)
    if not ok:
        errors.die(
            f"{detail}; record a human approval first: "
            f"work-queue approve-spec --issue {n} --spec {path}"
        )


def _spec_sync_state(path, outside_reason):
    """Compare the local marked spec with the published text, writing nothing.

    Returns (state, issue, detail, local_hash, published_hash). State is
    one of clean, drift, unpublished, or problem. An unreadable issue or
    comment read exits 2, as `sync-spec` does today.
    """
    issue, spec_in, marked, problem = _marked_spec(path, outside_reason)
    if problem:
        return "problem", issue, problem, "", ""
    local_hash = _spec_sync_hash(marked, issue)
    tracker.get().preflight()
    if spec_in == "comment":
        bodies = tracker.get().comment_bodies(issue)
        if bodies is None:
            errors.envfail(f"could not read the comments of #{issue}")
        newest = ""
        for text in bodies:
            if text.startswith(gates.SPEC_MARK):
                newest = text
        if not newest:
            return "unpublished", issue, f"#{issue} carries no published spec text", local_hash, ""
        published = newest
    else:
        current = tracker.get().get_issue(int(issue))
        if current is None:
            errors.envfail(f"could not read #{issue}")
        published = current.get("body") or ""
        if not published.lstrip().startswith(gates.SPEC_MARK):
            return "unpublished", issue, f"#{issue} carries no published spec text", local_hash, ""
    published_hash = _spec_sync_hash(published, issue)
    if local_hash == published_hash:
        return "clean", issue, f"spec in sync #{issue} (sha256: {local_hash})", local_hash, published_hash
    detail = (
        f"spec drift for #{issue}: published sha256:{published_hash} "
        f"local sha256:{local_hash}; run work-queue sync-spec --spec {path} to sync it"
    )
    return "drift", issue, detail, local_hash, published_hash


def cmd_verify_spec_sync(args, dry) -> int:
    path = _opt(args, "--spec") or ""
    outside_reason = _opt(args, "--outside-reason")
    _unknown(args, {"--spec", path, "--outside-reason", outside_reason})
    if not path:
        errors.die("usage: work-queue verify-spec-sync --spec F [--outside-reason TEXT]")
    if not Path(path).is_file():
        errors.die(f"no such spec file: {path}")
    state, issue, detail, local_hash, published_hash = _spec_sync_state(path, outside_reason)
    if state == "problem":
        errors.die(detail)
    if state == "unpublished":
        errors.die(f"{detail}; publish the spec first: work-queue publish-spec --spec {path}")
    if state == "drift":
        errors.die(detail)
    if state == "clean":
        print(detail)
        return 0
    errors.die(f"unknown spec sync state '{state}'; refusing to report success")


def cmd_approve_spec(args, dry) -> int:
    n = _opt(args, "--issue")
    path = _opt(args, "--spec")
    outside_reason = _opt(args, "--outside-reason")
    _unknown(args, {"--issue", n, "--spec", path, "--outside-reason", outside_reason})
    if not n or not path:
        errors.die("usage: work-queue approve-spec --issue N --spec F [--outside-reason TEXT]")
    if not n.isdigit():
        errors.die("--issue N must be a number")
    if not Path(path).is_file():
        errors.die(f"no such spec file: {path}")
    tracker.get().preflight()
    gates.gate_spec_location(path, outside_reason)
    gates.gate_spec_file(path, n)
    gates.gate_spec_published(n)
    gates.gate_unblocked(n)
    snapshot = tracker.get().get_issue(n)
    if snapshot is None:
        errors.envfail(f"could not read #{n}")
    gates.gate_kind(n, issue=snapshot)
    gates.gate_priority(n, issue=snapshot)
    topic = artefacts.frontmatter_field(path, "topic")
    revision = artefacts.frontmatter_field(path, "revision") or "1"
    state, _sync_issue, sync_detail, _local_hash, _published_hash = _spec_sync_state(path, outside_reason)
    if state != "clean":
        errors.die(sync_detail)
    _marked_issue, _spec_in, marked, problem = _marked_spec(path, outside_reason)
    if problem:
        errors.die(problem)
    approve_hash = _approval_hash(marked, n)
    login = tracker.get().login()
    if not login:
        errors.envfail("could not read the current login")
    if _is_bot_login(login):
        errors.die(f"login {login} is a bot; a human must approve #{n}")
    current_labels = " ".join(snapshot["labels"])
    approved, _detail = approval_state(path, n)
    if approved and (labels.has_label(current_labels, "agent:plan") or labels.has_label(current_labels, "agent:build")):
        approver = approval_login(n) or login
        if not dry and artefacts.frontmatter_field(path, "approved") != approver:
            retry = f"work-queue approve-spec --issue {n} --spec {path}"
            try:
                artefacts.set_frontmatter_fields(path, {"approved": approver})
            except (OSError, ValueError) as e:
                errors.drift(f"could not write the approved field to {path}: {e}; retry: {retry}")
            if artefacts.frontmatter_field(path, "approved") != approver:
                errors.drift(f"approved field did not land in {path}; retry: {retry}")
        print(f"already approved: #{n} spec {path} sha256:{approve_hash} by {approver}")
        return 0
    if not labels.has_label(current_labels, "human:approve"):
        errors.die(f"#{n} is not at human:approve; publish the spec first: work-queue publish-spec --spec {path} --issue {n}")
    if dry:
        if not approved:
            print(f"would: post approval marker on #{n} sha256:{approve_hash} by={login}")
        print(f"would: move #{n} to agent:plan")
        return 0
    if not approved:
        marker = f"{gates.APPROVE_MARK} rev={revision} spec={Path(path).name} sha256:{approve_hash} by={login} topic={topic} -->"
        marker_body = (
            marker + "\n"
            f"Approved by {login}."
        )
        _post_comment(n, marker_body, gates.APPROVE_MARK, False)
    labels.apply_queue_label(n, "agent:plan", False, known_labels=snapshot["labels"])
    labels.clear_assignees(n, False, assignees=snapshot["assignees"])
    _ensure_close_out(path, int(n))
    retry = f"work-queue approve-spec --issue {n} --spec {path}"
    read_labels = labels.labels_of(n)
    if read_labels is None or not labels.has_label(read_labels, "agent:plan"):
        errors.drift(f"#{n} is not at agent:plan after approval; retry: {retry}")
    read_ok, read_detail = approval_state(path, n)
    if not read_ok:
        errors.drift(f"approval marker on #{n} is invalid: {read_detail}; retry: {retry}")
    approver = approval_login(n) or login
    try:
        artefacts.set_frontmatter_fields(path, {"approved": approver})
    except (OSError, ValueError) as e:
        errors.drift(f"could not write the approved field to {path}: {e}; retry: {retry}")
    if artefacts.frontmatter_field(path, "approved") != approver:
        errors.drift(f"approved field did not land in {path}; retry: {retry}")
    print(f"issue: #{n}")
    print(f"spec: {path}")
    print("route: agent:plan")
    print(f"approval: sha256:{approve_hash} by {login}")
    print("next: writing-plans")
    print(f"work-queue: {__version__}")
    return 0


def cmd_approval_hash(args, dry) -> int:
    n = _opt(args, "--issue")
    path = _opt(args, "--spec")
    outside_reason = _opt(args, "--outside-reason")
    _unknown(args, {"--issue", n, "--spec", path, "--outside-reason", outside_reason})
    if not n or not path:
        errors.die("usage: work-queue approval-hash --issue N --spec F [--outside-reason TEXT]")
    if not n.isdigit():
        errors.die("--issue N must be a number")
    if not Path(path).is_file():
        errors.die(f"no such spec file: {path}")
    gates.gate_spec_location(path, outside_reason)
    owned = artefacts.frontmatter_field(path, "issue")
    if owned != n:
        errors.die(f"{path} names issue {owned or 'none'}, not #{n}")
    topic = artefacts.frontmatter_field(path, "topic")
    if not topic:
        errors.die(f"spec has no 'topic': {path}")
    body = _normalize_spec_for_sync(artefacts.body_without_frontmatter(path), int(n))
    if not artefacts.first_heading(body):
        errors.die(f"spec body has no heading: {path}")
    marked = _marked_text(topic, body)
    if len(marked.encode()) > 65536:
        errors.die(f"marked spec is {len(marked.encode())} bytes; the limit is 65536 bytes: {path}")
    print(f"sha256:{_approval_hash(marked, n)}")
    return 0


def cmd_verify_slice(args, dry) -> int:
    n = _opt(args, "--issue")
    spec = _opt(args, "--spec")
    plan = _opt(args, "--plan")
    branch = _opt(args, "--branch")
    base = _opt(args, "--base")
    outside_reason = _opt(args, "--outside-reason")
    _unknown(args, {"--issue", n, "--spec", spec, "--plan", plan, "--branch", branch,
                    "--base", base, "--outside-reason", outside_reason})
    if not n or not spec or not plan or not branch:
        errors.die(
            "usage: work-queue verify-slice --issue N --spec F --plan <dir>/00-index.md "
            "--branch B [--base REF] [--outside-reason TEXT]"
        )
    if not n.isdigit():
        errors.die("--issue N must be a number")
    if not Path(spec).is_file():
        errors.die(f"no such spec file: {spec}")
    if not Path(plan).is_file():
        errors.die(f"no such plan file: {plan}")
    tracker.get().preflight()
    base_ref = base or "main"
    passed = 0

    if gates.spec_published(n):
        passed += 1
        print(f"pass marker: #{n} is published")
    else:
        print(
            f"fail marker: #{n} carries no '{gates.SPEC_MARK}' marker in a comment or the body; "
            f"publish the spec first: work-queue publish-spec --spec {spec} --issue {n}"
        )

    ok, detail = gates.plan_seal_state(plan, n)
    if ok:
        passed += 1
        seal_detail = detail or f"seal verifies in {Path(plan).parent}"
        print(f"pass seal: {seal_detail}")
    else:
        print(f"fail seal: {detail}")

    kind = gates.bump_kind(spec)
    if kind:
        passed += 1
        print(f"pass bump: {kind}")
    else:
        print(f"fail bump: no bump kind line in {spec} (need patch, minor, or major)")

    state, _issue, detail, _local_hash, _published_hash = _spec_sync_state(spec, outside_reason)
    if state == "clean":
        passed += 1
        print(f"pass sync-clean: {detail}")
    elif state == "unpublished":
        print(
            f"fail sync-clean: {detail}; publish the spec first: "
            f"work-queue publish-spec --spec {spec}"
        )
    else:
        print(f"fail sync-clean: {detail}")

    count, detail = artefacts.branch_commit_count(branch, base_ref)
    if count > 0:
        passed += 1
        print(f"pass slice-commits: {detail}")
    else:
        print(f"fail slice-commits: {detail}")

    print(f"verify-slice #{n}: {passed}/5 predicates passed")
    return 0 if passed == 5 else 1


def cmd_sync_spec(args, dry) -> int:
    path = _opt(args, "--spec") or ""
    outside_reason = _opt(args, "--outside-reason")
    _unknown(args, {"--spec", path, "--outside-reason", outside_reason})
    if not path:
        errors.die("usage: work-queue sync-spec --spec F [--outside-reason TEXT]")
    if not Path(path).is_file():
        errors.die(f"no such spec file: {path}")
    issue, spec_in, marked, problem = _marked_spec(path, outside_reason)
    if problem:
        errors.die(problem)
    tracker.get().preflight()
    current = tracker.get().get_issue(int(issue))
    if current is None:
        errors.envfail(f"could not read #{issue}")
    if spec_in == "comment":
        bodies = tracker.get().comment_bodies(issue)
        if bodies is None:
            errors.envfail(f"could not read the comments of #{issue}")
        newest = ""
        for text in bodies:
            if text.startswith(gates.SPEC_MARK):
                newest = text
        already = _normalize_spec_for_sync(newest, int(issue)) == _normalize_spec_for_sync(marked, int(issue))
        if already:
            print(f"already synced #{issue}")
            return 0
        if dry:
            print(f"would: sync #{issue} comment from {path}")
            return 0
        _post_comment(issue, marked, gates.SPEC_MARK, False)
        print(f"synced #{issue} to {path} (spec_in: comment)")
        return 0
    current_body = current.get("body") or ""
    already = _normalize_spec_for_sync(current_body, int(issue)) == _normalize_spec_for_sync(marked, int(issue))
    if already:
        print(f"already synced #{issue}")
        return 0
    if dry:
        print(f"would: sync #{issue} body from {path}")
        return 0
    tracker.get().set_body(issue, marked, dry)
    read = tracker.get().get_issue(int(issue))
    readback = (read or {}).get("body") or ""
    if _normalize_spec_for_sync(readback, int(issue)) != _normalize_spec_for_sync(marked, int(issue)):
        errors.drift(f"the body of #{issue} does not carry the synced spec")
    print(f"synced #{issue} to {path} (spec_in: body)")
    return 0


def create_issue(
    title: str,
    body_text: str,
    kind_label: str,
    rung: str,
    extra_labels: list,
    dry: bool,
    priority_label: str = "",
    on_created=None,
) -> str:
    if dry:
        print(f"would: gh issue create --title {title} --body-file <tmp>", file=sys.stderr)
        return ""
    num = tracker.get().create_issue(title, body_text, dry)
    if not num:
        return ""
    if on_created is not None:
        on_created(num)
    labels.ensure_labels(dry)
    if rung:
        labels.apply_queue_label(num, rung, dry)
    if kind_label:
        labels.add_label(num, kind_label, dry)
    if priority_label:
        labels.add_label(num, priority_label, dry)
    for label in extra_labels:
        if label:
            labels.add_label(num, label, dry)
    return num


def _label_fail(path: str, n: int, kind: str, priority: str) -> None:
    """Report a partial publish and the exact retry command, then exit 3."""
    errors.drift(
        f"publish incomplete for #{n}: labels. "
        f"Retry: work-queue publish-spec --spec {path} --issue {n} "
        f"--kind {kind} --priority {priority}"
    )


def _route_fail(path: str, n: int, missing: str) -> None:
    """Report a partial publish and the exact retry command, then exit 3."""
    errors.drift(
        f"publish incomplete for #{n}: {missing}. "
        f"Retry: work-queue publish-spec --spec {path} --issue {n}"
    )


def _apply_route_labels(num, kind, priority, extra_labels, dry):
    labels.apply_queue_label(num, "human:approve", dry)
    labels.clear_assignees(num, dry)
    current = labels.labels_of(num) or ""
    if kind and not labels.kind_in(current):
        labels.add_label(num, kind, dry)
    if priority and not labels.priority_in(current):
        labels.add_label(num, priority, dry)
    for label in extra_labels:
        if label:
            labels.add_label(num, label, dry)


def cmd_publish_spec(args, dry) -> int:
    path = _opt(args, "--spec") or ""
    issue = _opt(args, "--issue")
    topic = _opt(args, "--topic")
    kind = _opt(args, "--kind")
    priority = _opt(args, "--priority")
    outside_reason = _opt(args, "--outside-reason")
    new = "--new" in args
    supplied_labels = []
    i = 0
    while i < len(args):
        if args[i] == "--label":
            supplied_labels.append(args[i + 1] if i + 1 < len(args) else "")
            i += 2
        else:
            i += 1
    known = {
        "--spec",
        path,
        "--issue",
        issue,
        "--new",
        "--topic",
        topic,
        "--kind",
        kind,
        "--label",
        "--priority",
        priority,
        "--outside-reason",
        outside_reason,
    }
    known.update(supplied_labels)
    _unknown(args, known)

    if (issue is not None) == new:
        errors.die("usage: work-queue publish-spec --spec F (--new --kind K --priority P | --issue N [--kind K] [--priority P])")
    if priority and not new and not labels.is_priority(priority):
        errors.die("--priority must be one of: " + " ".join(labels.PRIORITIES))
    if not Path(path).is_file():
        errors.die("no such spec file: " + path)
    gates.gate_spec_location(path, outside_reason)
    topic = topic or artefacts.frontmatter_field(path, "topic")
    if not topic:
        errors.die(f"spec has no 'topic': {path}")
    title = ""
    if new:
        title = _humanized_title(topic)
        if not title:
            errors.die(f"topic produces no title: {topic}: {path}")
    status = artefacts.frontmatter_field(path, "status")
    if status != "ready":
        errors.die(f"spec status is '{status or 'missing'}', not 'ready': {path}")
    gate = artefacts.frontmatter_field(path, "gate")
    if not gates.gate_passed(path):
        if gate.startswith("failed"):
            errors.die(f"spec records 'gate: {gate}': {path}")
        errors.die(f"spec has no gate verdict: {path}")
    owned = artefacts.frontmatter_field(path, "issue")
    adopt_owned = ""
    route_name = "human:approve"
    if owned and owned not in ("0", "none"):
        if new:
            if owned.isdigit():
                adopt_owned = owned
            else:
                errors.die(
                    f"{path} already names issue {owned}; publish it onto that issue with "
                    f"--issue {owned}, or clear the field to make a new one"
                )
        if not adopt_owned and owned != str(issue):
            errors.die(
                f"{path} already names issue {owned}, not #{issue}; "
                "one spec is published onto one issue"
            )
    body = artefacts.body_without_frontmatter(path)
    if not artefacts.first_heading(body):
        errors.die(f"spec body has no heading: {path}")
    if not gates._has_heading(path, ["Problem Statement"]):
        errors.die(f"spec has no '## Problem Statement': {path}")
    if not gates._has_heading(path, ["Success Criteria"]):
        errors.die(f"spec has no '## Success Criteria': {path}")
    marked = "<!-- spec: " + topic + " -->\n\n" + body
    size = len(marked.encode())
    if size > 65536:
        errors.die(f"marked spec is {size} bytes; the limit is 65536 bytes: {path}")

    if adopt_owned:
        named = tracker.get().get_issue(int(adopt_owned))
        if named is None:
            errors.envfail(f"could not read issue #{adopt_owned}")
        named_body = named.get("body") or ""
        same = _normalize_spec_for_duplicate(named_body, int(adopt_owned)).strip() == _normalize_spec_for_duplicate(marked, int(adopt_owned)).strip()
        if str(named.get("state") or "open").lower() == "open" and same:
            issue, new = adopt_owned, False
        else:
            errors.die(
                f"{path} already names issue {adopt_owned}; publish it onto that issue with "
                f"--issue {adopt_owned}, or clear the field to make a new one"
            )

    # Validate kind and priority before any tracker write.
    if new:
        if not kind or not labels.is_item_kind(kind):
            errors.die("--kind is required and must be one of: " + " ".join(labels.ITEM_KINDS))
        if not priority or not labels.is_priority(priority):
            errors.die("--priority is required and must be one of: " + " ".join(labels.PRIORITIES))
    else:
        if kind and not labels.is_item_kind(kind):
            errors.die("--kind must be one of: " + " ".join(labels.ITEM_KINDS))
        if priority and not labels.is_priority(priority):
            errors.die("--priority must be one of: " + " ".join(labels.PRIORITIES))
        # Read the existing labels before any write, including before dry-run.
        current_issue_labels = labels.labels_of(int(issue))
        if current_issue_labels is None:
            errors.envfail(f"could not read the labels of #{issue}")
        existing_kind = labels.kind_in(current_issue_labels)
        existing_priority = labels.priority_in(current_issue_labels)
        if kind:
            if existing_kind and kind != existing_kind:
                errors.die(
                    f"already has {existing_kind}"
                )
        else:
            kind = existing_kind
        if priority:
            if existing_priority and priority != existing_priority:
                errors.die(
                    f"already has {existing_priority}"
                )
        else:
            priority = existing_priority
        if not kind:
            errors.die(
                f"#{issue} is missing a kind label; fix with: work-queue kind --issue {issue} "
                f"--to kind:bug|kind:feature|kind:task"
            )
        if not priority:
            errors.die(
                f"#{issue} is missing a priority label; fix with: work-queue priority --issue {issue} "
                f"--to priority:urgent|high|normal|low"
            )
        # The linked-blocker read needs the repo slug; the write-path preflight is after the dry-run return.
        tracker.get().preflight()
        gates.gate_unblocked(issue)

    # --label accepts extra labels only.
    for label in supplied_labels:
        if label in labels.vocab_names():
            errors.die("--label accepts extra labels only: " + label)
        if label and label not in labels.extra_labels():
            errors.die(f"--label {label} is not on the repo extra label list")

    extra_labels = list(supplied_labels)

    # Read the open issues before the dry run so both runs make the same decision.
    matches = []
    if new:
        open_issues = tracker.get().list_issues(state="open")
        if open_issues is None:
            errors.envfail("could not read the open issues")
        matches = [
            item["number"] for item in open_issues
            if (item.get("body") or "").strip() == marked.strip()
        ]
        if len(matches) > 1:
            errors.die(
                "several open issues carry this spec body: "
                + ", ".join(f"#{n}" for n in matches)
            )

    # Dry run: validate and print the plan, write nothing.
    if dry:
        if new and matches:
            target = "#" + str(matches[0])
        else:
            target = "a new issue" if new else "#" + str(issue)
        print(f"would: publish {path} to {target}")
        print(f"would: apply labels: " + " ".join(["human:approve", kind, priority] + extra_labels).strip())
        print("would: post the triage marker if absent")
        print("would: append the close-out line to " + path)
        return 0

    triage_status = "posted"
    close_line = ""

    if new:
        tracker.get().preflight()
        labels.ensure_labels(False)
        spec_in = "body"
        if matches:
            num = str(matches[0])
            current_adopt_labels = labels.labels_of(int(num))
            if current_adopt_labels is None:
                errors.envfail(f"could not read the labels of #{num}")
            existing_kind = labels.kind_in(current_adopt_labels)
            existing_priority = labels.priority_in(current_adopt_labels)
            if existing_kind and existing_kind != kind:
                errors.die(f"#{num} already has {existing_kind}")
            if existing_priority and existing_priority != priority:
                errors.die(f"#{num} already has {existing_priority}")
            # Record the issue before labels attach so a failed label step can retry it.
            artefacts.set_frontmatter_fields(path, {"issue": num, "spec_in": spec_in})
            if labels.has_label(current_adopt_labels, "agent:build"):
                route_name = "agent:build"
            elif labels.has_label(current_adopt_labels, "agent:plan") and approval_state(path, int(num))[0]:
                route_name = "agent:plan"
            else:
                try:
                    _apply_route_labels(num, kind, priority, extra_labels, False)
                except SystemExit:
                    _label_fail(path, int(num), kind, priority)
            print(f"adopted existing issue #{num}")
        else:
            def record(created_num: str) -> None:
                artefacts.set_frontmatter_fields(path, {"issue": created_num, "spec_in": "body"})

            try:
                num = create_issue(
                    title, marked, kind, route_name, extra_labels, False, priority,
                    on_created=record,
                )
            except SystemExit:
                created = artefacts.frontmatter_field(path, "issue")
                if created and created not in ("0", "none"):
                    _label_fail(path, int(created), kind, priority)
                raise
            if not num:
                errors.die("could not create a spec issue")
    else:
        num = str(issue)
        tracker.get().preflight()
        bodies = tracker.get().comment_bodies(num)
        if bodies is None:
            errors.envfail(f"could not read the comments of #{num}")
        issue_obj_for_body = tracker.get().get_issue(num)
        issue_body = (issue_obj_for_body.get("body") if issue_obj_for_body else "") or ""
        newest = ""
        for text in bodies:
            if text.startswith("<!-- spec:"):
                newest = text
        identical = False
        if _normalize_spec_for_duplicate(issue_body, int(num)).strip() == _normalize_spec_for_duplicate(marked, int(num)).strip():
            spec_in = "body"
            identical = True
        elif _normalize_spec_for_duplicate(newest, int(num)).strip() == _normalize_spec_for_duplicate(marked, int(num)).strip():
            print(f"#{num} already carries this spec comment; nothing posted")
            spec_in = "comment"
            identical = True
        else:
            _post_comment(num, marked, gates.SPEC_MARK, False)
            spec_in = "comment"
        # Write the frontmatter as soon as the spec is published.
        artefacts.set_frontmatter_fields(path, {"issue": str(num), "spec_in": spec_in})
        # Route the existing issue onto the plan rung and release any claim.
        # An identical repeat keeps a build rung instead of moving it back.
        apply_route = True
        if identical:
            current_route_labels = labels.labels_of(int(num))
            if current_route_labels is None:
                errors.envfail(f"could not read the labels of #{num}")
            if labels.has_label(current_route_labels, "agent:build"):
                route_name = "agent:build"
                apply_route = False
            elif labels.has_label(current_route_labels, "agent:plan") and approval_state(path, int(num))[0]:
                route_name = "agent:plan"
                apply_route = False
        if apply_route:
            try:
                _apply_route_labels(num, kind, priority, extra_labels, False)
            except SystemExit:
                _label_fail(path, int(num), kind, priority)

    # Post the triage marker once when absent.
    if gates.comment_count(num, gates.TRIAGE_MARK) == 0:
        marker_body = (
            "<!-- triage: route=human:approve | reject=- -->\n"
            "Routed to human:approve with a published spec: " + kind + ", " + priority + ".\n"
            "> *This was generated by AI during triage.*"
        )
        try:
            _post_comment(num, marker_body, gates.TRIAGE_MARK, False)
        except SystemExit:
            _route_fail(path, int(num), "triage marker")
        if gates.comment_count(num, gates.TRIAGE_MARK) == 0:
            _route_fail(path, int(num), "triage marker")
        triage_status = "posted"
    else:
        triage_status = "already present"

    close_line = _ensure_close_out(path, int(num))

    # Final route checks before exit 0.
    current_labels = labels.labels_of(num) or ""
    queue_present = [name for name in labels.vocab_names() if labels.is_queue(name) and labels.has_label(current_labels, name)]
    if len(queue_present) != 1 or queue_present[0] != route_name:
        _route_fail(path, int(num), f"{route_name} rung")
    kinds = [k for k in labels.ITEM_KINDS if labels.has_label(current_labels, k)]
    if len(kinds) != 1:
        _route_fail(path, int(num), "kind label")
    priorities = [p for p in labels.PRIORITIES if labels.has_label(current_labels, p)]
    if len(priorities) != 1:
        _route_fail(path, int(num), "priority label")
    if artefacts.frontmatter_field(path, "issue") != str(num):
        _route_fail(path, int(num), "frontmatter issue")
    issue_obj = tracker.get().get_issue(num)
    spec_ok = False
    if issue_obj is not None and str(issue_obj.get("body") or "").lstrip().startswith(gates.SPEC_MARK):
        spec_ok = True
    if not spec_ok and gates.comment_count(num, gates.SPEC_MARK) > 0:
        spec_ok = True
    if not spec_ok:
        _route_fail(path, int(num), "spec marker")
    if gates.comment_count(num, gates.TRIAGE_MARK) == 0:
        _route_fail(path, int(num), "triage marker")
    if not any(line == close_line for line in Path(path).read_text().splitlines()):
        _route_fail(path, int(num), "close-out line")

    url = ""
    if issue_obj is not None:
        url = issue_obj.get("url") or ""
    if not url:
        _route_fail(path, int(num), "issue URL")

    print(f"issue: {url}")
    print(f"spec: {path}")
    print(f"route: {route_name}")
    print(f"triage: {triage_status}")
    print(f"close-out: {close_line}")
    if route_name == "human:approve":
        print(f"next: work-queue approve-spec --issue {num} --spec {path}")
    else:
        print("next: writing-plans")
    print(f"work-queue: {__version__}")
    print("stop: publish complete; wait for a user request before planning or coding")
    return 0


def _recovery_verdict(n):
    """(status, gate, revision) from what the label and the plan index prove."""
    current = labels.labels_of(n) or ""
    planned = any(
        labels.has_label(current, rung) for rung in ("human:approve", "agent:plan", "agent:build")
    )
    revision = "1"
    directory = artefacts.plan_dir_for(n)
    if directory:
        index = os.path.join(directory, artefacts.resolved("plan_index", "00-index.md"))
        recorded = artefacts.frontmatter_field(index, "spec")
        if "@" in recorded:
            tail = recorded.rsplit("@", 1)[1].strip()
            if tail.isdigit():
                revision = tail
    if planned:
        return (
            "ready",
            f"passed — recovered {date.today().isoformat()} from tracker",
            revision,
        )
    return "draft", "needs-recovery", revision


def _recovered_file(issue, text, spec_comments, read):
    """Where a recovered spec lands, and its text. One issue keeps one file."""
    existing = artefacts.spec_path_for(issue)
    if existing:
        errors.die(
            f"#{issue} already has a spec file at {existing}; "
            "read it before recovering another"
        )
    marker = re.match(r"<!-- spec: (.+?) -->\n\n", text)
    topic = marker.group(1).strip() if marker else slug_of(read["title"])
    body = text[marker.end():] if marker else text
    spec_in = "comment" if spec_comments else "body"
    status, gate, revision = _recovery_verdict(issue)
    recovered = date.today().isoformat()
    base = artefacts.head_commit()
    stamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    path = Path(artefacts.resolved("specs", ".ai/specs")) / (
        f"{stamp}-{slug_of(topic)}-design.md"
    )
    front_lines = [
        "---",
        f"topic: {topic}",
        f"status: {status}",
        f"gate: {gate}",
        f"issue: {issue}",
        f"spec_in: {spec_in}",
        f"revision: {revision}",
        f"recovered: {recovered}",
    ]
    if base:
        front_lines.append(f"base: {base}")
    front_lines.append("---")
    front = "\n".join(front_lines) + "\n\n"
    # Append ## Revisions table if not present
    if "## Revisions" not in body:
        body = body.rstrip() + "\n\n## Revisions\n\n"
        body += "| Rev | Date | Base | What changed |\n"
        body += "|-----|------|------|--------------|\n"
        body += f"| {revision} | {recovered} | {base or 'none'} | recovered from the tracker |\n"
    return path, front + body


def recover_to_file(n, dry=False):
    """Recover a spec to a file. Returns (path, status) or ("", "") when no spec text."""
    read = tracker.get().get_issue(n)
    if read is None:
        errors.envfail(f"could not read #{n}")
    marked = tracker.get().comment_bodies(n)
    if marked is None:
        errors.envfail(f"could not read #{n}")
    spec_comments = [t for t in marked if t.startswith("<!-- spec:")]
    text = spec_comments[-1] if spec_comments else read["body"]
    if not spec_comments and not text.lstrip().startswith(gates.SPEC_MARK):
        return "", ""
    path, content = _recovered_file(n, text, spec_comments, read)
    if not dry:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    # Under dry no file exists, so status cannot be read back from it; derive it
    # from the content that was (or would be) written instead.
    status = ""
    for line in content.splitlines():
        if line.startswith("status: "):
            status = line[len("status: "):].strip()
            break
    return str(path), status


def cmd_recover_spec(args, dry) -> int:
    issue = _opt(args, "--issue")
    write = "--write" in args
    _unknown(args, {"--issue", issue, "--write"})
    if not issue:
        errors.die("usage: work-queue recover-spec --issue N [--write]")
    tracker.get().preflight()
    if write:
        path, status = recover_to_file(issue, dry=dry)
        if not path:
            errors.die(f"#{issue} carries no spec text to recover; write the spec instead")
        if dry:
            print(f"would write {path}")
            return 0
        print(f"wrote {path}")
        base = artefacts.head_commit()
        if base:
            print(f"base: {base} is the recovery commit, not the commit its gate passed at")
        else:
            print("no base: field; treat this file as unverified until re-planned")
        if status == "ready":
            print(f"next: work-queue move --issue {issue} --to agent:plan --spec {path}")
        else:
            print(f"next: finish the draft at {path} (status: {status})")
        return 0
    # print-only path keeps today's behaviour
    read = tracker.get().get_issue(issue)
    if read is None:
        errors.envfail(f"could not read #{issue}")
    marked = tracker.get().comment_bodies(issue)
    if marked is None:
        errors.envfail(f"could not read #{issue}")
    spec_comments = [t for t in marked if t.startswith("<!-- spec:")]
    text = spec_comments[-1] if spec_comments else read["body"]
    if not text:
        if tracker.get().get_issue(issue) is None:
            errors.die(f"no such issue: #{issue}")
    print(text)
    return 0


def _title_key(title):
    """A title's identity for comparison: letter case and repeated whitespace do not count."""
    return " ".join(title.split()).casefold()


def cmd_create(args, dry):
    title = _opt(args, "--title")
    path = _opt(args, "--body-file")
    kind = _opt(args, "--kind")
    priority = _opt(args, "--priority")
    park = _opt(args, "--park")
    has_park = "--park" in args
    allow_dup = "--allow-duplicate" in args
    extra_labels = []
    i = 0
    while i < len(args):
        if args[i] == "--label":
            extra_labels.append(args[i + 1] if i + 1 < len(args) else "")
            i += 2
        else:
            i += 1
    known = {"--title", title, "--body-file", path, "--kind", kind,
             "--priority", priority, "--park", park, "--label", "--allow-duplicate"}
    known.update(extra_labels)
    _unknown(args, known)

    if not title or not path:
        errors.die("usage: work-queue create --title T --body-file F")
    text = _body_text(path)
    if not artefacts.first_heading(text):
        errors.die("body has no heading: " + path)
    if has_park and park not in PARK_TARGETS:
        errors.die("--park must be one of: " + " ".join(PARK_TARGETS))
    if kind and not labels.is_item_kind(kind):
        errors.die("--kind must be one of: " + " ".join(labels.ITEM_KINDS))
    if priority and not labels.is_priority(priority):
        errors.die("--priority must be one of: " + " ".join(labels.PRIORITIES))
    # A question waits for an answer before anyone can say what the work is, so it is the
    # one park target that takes no kind.
    queued = (bool(park) and park != "human:question") or any(
        labels.is_queue(label) for label in extra_labels
    )
    if queued and not kind:
        errors.die("--kind is required when the issue lands in the queue; human:question is the exception")
    agent_landing = any(label.startswith("agent:") for label in extra_labels)
    priority_values = {priority} if priority else set()
    priority_values.update(label for label in extra_labels if label.startswith("priority:"))
    for label in extra_labels:
        if label.startswith("priority:") and not labels.is_priority(label):
            errors.die(f"{label} is not a valid priority: " + " ".join(labels.PRIORITIES))
    if len(priority_values) > 1:
        errors.die("--priority takes one value: " + " ".join(sorted(priority_values)))
    if agent_landing and not priority:
        errors.die("--priority is required when the issue lands on an agent lane: " + " ".join(labels.PRIORITIES))
    extras = [label for label in extra_labels if label and label not in labels.vocab_names()]
    if extras and labels.CONTAINER_KIND in extra_labels:
        errors.die("extra labels are not allowed on an epic: " + " ".join(extras))
    parked_at = [park] if park in ("human:question", "human:info") else []
    parked_at += [label for label in extra_labels if label in ("human:question", "human:info")]
    if extras and parked_at:
        errors.die(f"extra labels are not allowed on an issue parked at {parked_at[0]}: " + " ".join(extras))
    listed = labels.extra_labels()
    for label in extras:
        if label not in listed:
            errors.die(f"--label {label} is not on the repo extra label list")
    tracker.get().preflight()

    if not allow_dup:
        open_issues = tracker.get().list_issues(state="open")
        if open_issues is None:
            errors.envfail("could not list the open issues to check the title")
        wanted = _title_key(title)
        matches = [issue for issue in open_issues if _title_key(issue["title"]) == wanted]
        if matches:
            existing = min(matches, key=lambda issue: issue["number"])
            errors.die(
                f"an open issue already has this title: #{existing['number']} {existing['url']}. "
                "Use --allow-duplicate to create it anyway."
            )

    num = create_issue(title, text, kind or "", park or "", extra_labels, dry, priority or "")
    if dry:
        return 0
    if not num:
        errors.die("could not create an issue titled: " + title)
    print("#" + num)
    return 0


def cmd_promote(args, dry):
    path = _opt(args, "--file")
    if not path:
        errors.die("usage: work-queue promote --file <inbox file>")
    if not Path(path).is_file():
        errors.die(f"no such file: {path}")
    if not artefacts.frontmatter_field(path, "captured"):
        errors.die(f"{path} has no 'captured:' frontmatter, so it is not a capture")
    if artefacts.frontmatter_field(path, "issue"):
        errors.die(f"{path} is already promoted, its frontmatter names an issue")
    title = artefacts.frontmatter_field(path, "title")
    if not title:
        errors.die(f"{path} has no 'title:' frontmatter")
    # Checked before the issue exists, so a bad value leaves no half-made issue behind.
    kind = artefacts.frontmatter_field(path, "kind")
    if kind and not labels.is_item_kind("kind:" + kind):
        errors.die(f"{path} records 'kind: {kind}', which is not one of: " + " ".join(k.split(':', 1)[1] for k in labels.ITEM_KINDS))
    tracker.get().preflight()
    if dry:
        print(f"would: gh issue create --title {title} --body-file {path}")
        print(f"would: park the new issue at human:triage and write issue: into {path}")
        if kind:
            print(f"would: record kind: {kind} on the new issue")
        return 0

    num = create_issue(
        title,
        artefacts.body_without_frontmatter(path),
        ("kind:" + kind) if kind else "",
        "human:triage",
        [],
        dry,
    )
    if not num:
        errors.die(f"could not create an issue from {path}")
    promote_file(path, num)
    print(f"#{num} promoted from {path}")
    return 0


def cmd_icebox(args, dry):
    tracker.get().preflight()
    deferred = tracker.get().list_issues(state="closed", label="deferred")
    if deferred is None:
        errors.envfail("could not list the deferred issues")
    for issue in deferred:
        print(f"#{issue['number']}\t{issue['title']}")
    return 0


def cmd_triage(args, dry):
    n = _opt(args, "--issue")
    if not n:
        errors.die("usage: work-queue triage --issue N")
    tracker.get().preflight()
    issue = tracker.get().get_issue(n)
    if issue is None:
        errors.envfail(f"could not read the body of #{n}")
    body = issue["body"]
    current = labels.labels_of(n)
    if current is None:
        errors.envfail(f"could not read the labels of #{n}")
    bodies = tracker.get().comment_bodies(n)
    if bodies is None:
        errors.envfail(f"could not read the comments of #{n}")
    tri = ""
    for text in bodies:
        if text.startswith(gates.TRIAGE_MARK):
            tri = text
    spec = artefacts.spec_path_for(n)
    plan = artefacts.plan_dir_for(n)
    headings = ",".join(m.strip("# ").strip() for m in re.findall(r"^#+ *[A-Za-z ]+", body, re.M))
    print(f"#{n} labels: {current or 'none'}")
    print(f"body headings: {headings}")
    print("outcome/boundary: " + ("yes" if gates._has_heading_text(body, ["Outcome", "Boundary"]) else "no"))
    print(f"spec: {spec or 'none'}")
    print(f"plan: {plan or 'none'}")
    print(f"last triage marker: {tri or 'none'}")
    print("exits: agent:spec | agent:plan | human:info | question | close")
    print("this command decides nothing; the skill does.")
    return 0


def cmd_migrate(args, dry):
    path = _opt(args, "--map")
    if not path:
        errors.die("usage: work-queue migrate --map FILE   (lines: old->new, or old->- to drop)")
    if not Path(path).is_file():
        errors.die(f"no such map file: {path}")
    tracker.get().preflight()
    labels.ensure_labels(dry)
    for raw in Path(path).read_text().splitlines():
        line = raw.split("#", 1)[0].strip()
        if not line:
            continue
        if "->" not in line:
            errors.die(f"map line needs old->new: {line}")
        old, new = line.split("->", 1)
        old, new = old.strip(), new.strip()
        if not old:
            continue
        listed = tracker.get().list_issues(state="all", label=old)
        if listed is None:
            errors.envfail("could not list the issues")
        numbers = [i["number"] for i in listed]
        for n in numbers:
            if new != "-":
                tracker.get().add_label(n, new, dry)
            tracker.get().remove_label(n, old, dry)
            print(f"#{n}: {old} → {new}")
        tracker.get().delete_label(old, dry)
        if dry:
            print(f"label '{old}' would be deleted")
        else:
            remaining = tracker.get().label_names()
            if remaining is None:
                errors.warn(f"could not verify the deletion of label '{old}'")
            elif old in remaining:
                errors.warn(f"could not delete label '{old}'")
            else:
                print(f"label '{old}' gone")
    print("migrate done. Next: work-queue verify")
    return 0


def _checks_verdict(checks):
    failed = [c for c in checks if c.get("bucket") in ("fail", "cancel")]
    if failed:
        return ("fail", failed)
    if [c for c in checks if c.get("bucket") == "pending"]:
        return ("pending", [])
    return ("pass", [])


def cmd_wait(args, dry):
    pr = _opt(args, "--pr")
    timeout = _opt(args, "--timeout", "600")
    interval = _opt(args, "--interval", "60")
    _unknown(args, {"--pr", pr, "--timeout", timeout, "--interval", interval})
    if not pr:
        errors.die("usage: work-queue wait --pr N [--timeout SECS] [--interval SECS]")
    try:
        timeout = int(timeout)
    except (TypeError, ValueError):
        errors.die("--timeout takes 1 to 1800 seconds")
    if not 1 <= timeout <= 1800:
        errors.die("--timeout takes 1 to 1800 seconds")
    try:
        interval = int(interval)
    except (TypeError, ValueError):
        errors.die("--interval takes 15 to 120 seconds")
    if not 15 <= interval <= 120:
        errors.die("--interval takes 15 to 120 seconds")
    if dry:
        print(f"would wait for checks on #{pr}")
        return 0
    tracker.get().preflight()
    start = time.monotonic()
    while True:
        checks = tracker.get().pr_checks(pr)
        if not checks:
            print(f"no checks on #{pr}; nothing to wait for")
            return 0
        verdict, failed = _checks_verdict(checks)
        if verdict == "pass":
            print(f"checks green on #{pr} ({len(checks)} checks)")
            return 0
        if verdict == "fail":
            print(f"check failed on #{pr}: {failed[0].get('name')}")
            return 1
        remaining = timeout - (time.monotonic() - start)
        if remaining <= 0:
            print(
                f"checks still pending on #{pr} after {timeout}s; "
                f"recheck with: work-queue wait --pr {pr} --timeout {timeout} --interval {interval}"
            )
            return 1
        time.sleep(min(interval, remaining))


def cmd_url(args, dry):
    n = _opt(args, "--issue")
    _unknown(args, {"--issue", n})
    if not n or not n.isdigit():
        errors.die("usage: work-queue url --issue N")
    tracker.get().preflight()
    issue = tracker.get().get_issue(n)
    url = (issue or {}).get("url") or ""
    if not url:
        errors.die(f"no URL resolved for #{n}")
    print(url)
    return 0
