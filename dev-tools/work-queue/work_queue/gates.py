"""The five gates a rung transition has to pass.

Each one refuses with the reason, and the reason names the fix, because an agent
reads the refusal and nothing else.
"""

import re
import shutil
from pathlib import Path

from . import artefacts, errors, labels, tracker

SPEC_MARK = "<!-- spec:"
CHRONOLOGY_MARK = "<!-- chronology:"
TRIAGE_MARK = "<!-- triage:"
SPEC_REJECT_MARK = "<!-- spec-reject:"
APPROVE_MARK = "<!-- approve:"


def _labels(n, issue=None):
    """Label string for an issue, refusing loudly when the read failed."""
    if issue is not None:
        return " ".join(issue["labels"])
    current = labels.labels_of(n)
    if current is None:
        errors.envfail(f"could not read the labels of #{n}")
    return current


def _body(n, issue=None):
    """Body text for an issue, refusing loudly when the read failed."""
    if issue is not None:
        return issue["body"]
    issue = tracker.get().get_issue(n)
    if issue is None:
        errors.envfail(f"could not read the body of #{n}")
    return issue["body"]


def gate_kind(n, issue=None):
    """Every rung needs a recorded kind: an untyped issue cannot enter the queue."""
    if not labels.kind_in(_labels(n, issue)):
        errors.die(
            f"#{n} has no kind label. Record what the work is first: "
            f"work-queue kind --issue {n} --to kind:bug"
        )


def gate_priority(n, issue=None):
    """Every rung needs a recorded priority: an unprioritised issue cannot be ordered."""
    if not labels.priority_in(_labels(n, issue)):
        errors.die(
            f"#{n} has no priority label. Set one first: "
            f"work-queue priority --issue {n} --to priority:<value>"
        )


def _has_heading_text(text, words):
    """A heading such as `## Outcome`, matched on a case-insensitive line start."""
    return bool(re.search(rf"^#+ *({'|'.join(words)})", text or "", re.I | re.M))


def _has_heading(path, words):
    try:
        return _has_heading_text(Path(path).read_text(), words)
    except OSError:
        return False


def gate_answered(n, issue=None):
    """A question ticket has no answer until the body carries one.

    The triage marker alone would satisfy gate_scope, so without this a question
    could reach a rung with nothing written in it.
    """
    if not labels.has_label(_labels(n, issue), "human:question"):
        return
    body = _body(n, issue)
    if not _has_heading_text(body, ["Outcome", "Boundary"]):
        errors.die(
            f"#{n} is at human:question and the body holds no answer; write \"## Outcome\" and "
            "\"## Boundary\" from what the question settled, then retry"
        )


def comment_count(n, prefix):
    comments = tracker.get().list_comments(n)
    if comments is None:
        errors.envfail(f"could not read the comments of #{n}")
    count = 0
    for comment in comments:
        if str(comment["body"]).startswith(prefix):
            count += 1
    return count


def gate_scope(n, projected_status="", announce=None, issue=None):
    """A scope ticket needs material to write a spec from, or a triage marker."""
    body = _body(n, issue)
    if not re.search(r"^#+ *(Outcome|Boundary)", body, re.I | re.M):
        if comment_count(n, TRIAGE_MARK) == 0:
            errors.die(
                f"#{n} has neither Outcome/Boundary headings nor a triage marker; "
                "nothing to write a spec from"
            )
    path = artefacts.spec_path_for(n)
    status = projected_status or (artefacts.frontmatter_field(path, "status") if path else "")
    if status == "ready":
        if not path:
            errors.die(f"#{n} already has a ready spec; publish it and record a human approval instead")
        errors.die(f"#{n} already has a ready spec at {path}; publish it and record a human approval instead")
    if announce is None:
        announce = projected_status == ""
    if path and announce:
        print(f"#{n} returns to agent:spec to finish the draft at {path} (status: {status or 'missing'})")


def open_blockers(n):
    """The sorted open blocker numbers for n, from linked edges only.

    Returns [] when nothing blocks n. Exits 2 when the open-issue set or the linked
    edges cannot be read: an unreadable dependency view is not "no blockers".
    Linked `blocked_by` edges are the only dependency source.
    """
    open_numbers = tracker.get().open_issue_numbers()
    if open_numbers is None:
        errors.envfail("could not read the open issues")
    linked = tracker.get().linked_blockers(int(n))
    if linked is None:
        errors.envfail(f"could not read the linked blockers of #{n}")
    named = set(linked)
    return sorted(b for b in named if b in open_numbers)


def gate_unblocked(n):
    """A blocked issue cannot enter the spec or plan rung."""
    blockers = open_blockers(n)
    if blockers:
        names = ", ".join(f"#{b}" for b in blockers)
        errors.die(
            f"#{n} is blocked by open work: {names}. Wait for each blocker to close, "
            "or close the blocker first"
        )


def gate_passed(path):
    """The gate is a verdict. A spec that never ran it has no verdict to read."""
    verdict = artefacts.frontmatter_field(path, "gate").split(" — ")[0]
    return verdict.strip() == "passed"


def _outside_specs(path):
    """The specs directory when `path` sits outside it, else None."""
    target = Path(path).resolve()
    specs = Path(artefacts.resolved("specs", ".ai/specs")).resolve()
    if target.is_relative_to(specs):
        return None
    return specs


def location_problem(path, reason=""):
    """The outside-specs refusal text for `path`, or "" when it may sit there."""
    specs = _outside_specs(path)
    if specs is None or reason:
        return ""
    return (
        f"spec {path} is outside the specs directory {specs}; move it there, "
        "or pass --outside-reason TEXT to accept it where it is"
    )


def gate_spec_location(path, reason=""):
    """A spec belongs in the directory `ai-path` owns."""
    problem = location_problem(path, reason)
    if problem:
        errors.die(problem)
    specs = _outside_specs(path)
    if specs is not None and reason:
        errors.warn(f"spec {path} is outside {specs}; accepted for: {reason}")


def gate_spec_file(path, n):
    if not Path(path).is_file():
        errors.die(f"no such spec file: {path}")
    if not _has_heading(path, ["Problem Statement"]):
        errors.die(f"spec has no '## Problem Statement': {path}")
    if not _has_heading(path, ["Success Criteria"]):
        errors.die(f"spec has no '## Success Criteria': {path}")
    topic = artefacts.frontmatter_field(path, "topic")
    status = artefacts.frontmatter_field(path, "status")
    if not topic:
        errors.die(f"spec frontmatter has no 'topic': {path}")
    if status != "ready":
        errors.die(f"spec status is '{status or 'missing'}', not 'ready': {path}")
    if not gate_passed(path):
        recorded = artefacts.frontmatter_field(path, "gate")
        if recorded.startswith("failed"):
            errors.die(
                f"spec records 'gate: {recorded}'; answer that line "
                f"and re-run the gate, or keep status: needs-triage and park it: {path}"
            )
        errors.die(
            f"spec has no gate verdict; write 'gate: passed' after the readiness gate, "
            f"or keep status: needs-triage and park it: {path}"
        )
    owned = artefacts.frontmatter_field(path, "issue")
    if n and owned and owned != str(n):
        if owned == "0":
            errors.die(f"spec frontmatter still says 'issue: 0'; write 'issue: {n}', then re-run")
        errors.die(f"spec is owned by issue {owned}, not #{n}")


def gate_spec(path, n, outside_reason=""):
    if not path:
        errors.die("--spec FILE is required to move to agent:plan")
    gate_spec_location(path, outside_reason)
    gate_spec_file(path, n)
    gate_spec_published(n)


def spec_published(n):
    """True when a spec comment or a body-start marker counts as published."""
    if comment_count(n, SPEC_MARK) > 0:
        return True
    return _body(n).lstrip().startswith(SPEC_MARK)


def bump_kind(path):
    """The bump kind recorded in the spec body, or "" when no kind line is there."""
    match = re.search(
        r"bump kind:[ \t]*(patch|minor|major)\b",
        artefacts.body_without_frontmatter(path),
        re.I,
    )
    return match.group(1).lower() if match else ""


def gate_spec_published(n):
    """A spec comment or a body-start marker counts as published."""
    if spec_published(n):
        return
    errors.die(
        f"#{n} carries no '{SPEC_MARK}' marker in a comment or the body; "
        "publish the spec first: work-queue publish-spec"
    )


def plan_seal_state(path, n):
    """Return the seal verdict for a plan path and issue number.

    This mirrors the seal half of gate_plan without the marker check.
    Return the ok flag and a detail string.
    Return True for a plan with no issue.
    Carry the warning text as detail in that case.
    Return False when a check fails.
    Carry the refusal text as detail in that case.
    """
    index_name = artefacts.resolved("plan_index", "00-index.md")
    if not str(path).endswith("/" + index_name):
        return False, f"--plan must be <plan dir>/{index_name}, got: {path}"
    directory = str(Path(path).parent)
    seal = artefacts.resolved("seal", "SEAL.sha256")
    if not (Path(directory) / seal).is_file():
        return False, f"no {seal} in {directory}; seal the plan before it can be built"
    tool = artefacts.seal_tool()
    if not tool:
        return False, f"neither sha256sum nor shasum is installed; cannot verify the seal in {directory}"
    if not shutil.which(tool[0]):
        return False, f"seal tool '{tool[0]}' is not installed; cannot verify the seal in {directory}"
    if not artefacts.seal_ok(directory):
        return False, f"seal does not verify in {directory}; re-seal before it can be built"
    owned = artefacts.frontmatter_field(path, "issue")
    if not owned:
        return True, "plan has no 'issue:' frontmatter; verify will not be able to trace it"
    if owned != str(n):
        return False, f"plan is owned by issue {owned}, not #{n}"
    return True, ""


def gate_plan(path, n):
    gate_spec_published(n)
    if not path:
        errors.die("--plan PATH is required to move to agent:build")
    index_name = artefacts.resolved("plan_index", "00-index.md")
    if not path.endswith("/" + index_name):
        errors.die(f"--plan must be <plan dir>/{index_name}, got: {path}")
    if not Path(path).is_file():
        errors.die(f"no such plan file: {path}")
    ok, detail = plan_seal_state(path, n)
    if not ok:
        errors.die(detail)
    if detail:
        errors.warn(detail)


def gate_build_claim(n, directory):
    """The build claim needs the marker and a seal that verifies."""
    gate_spec_published(n)
    if not directory:
        errors.die(
            f"no sealed plan names #{n}; write and seal a plan first, "
            f"then move to agent:build --plan <plan dir>/00-index.md"
        )
    seal = artefacts.resolved("seal", "SEAL.sha256")
    if not (Path(directory) / seal).is_file():
        errors.die(f"no {seal} in {directory}; seal the plan before it can be built")
    tool = artefacts.seal_tool()
    if not tool:
        errors.die(f"neither sha256sum nor shasum is installed; cannot verify the seal in {directory}")
    if not shutil.which(tool[0]):
        errors.die(f"seal tool '{tool[0]}' is not installed; cannot verify the seal in {directory}")
    if not artefacts.seal_ok(directory):
        errors.die(f"seal does not verify in {directory}; re-seal before it can be built")
