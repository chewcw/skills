"""The label vocabulary and every label write.

This is the only module that changes a label on an issue, which is what makes the
read-back checks possible: a write that silently missed is reported, not assumed.
"""

from . import errors, gh

import os
import sys

# Name, colour, description. Order matters: `init` creates them in this order.
VOCAB = [
    ("agent:spec", "FBCA04", "Scope settled; an agent writes the spec"),
    ("agent:plan", "1D76DB", "Spec passed the readiness gate; an agent writes the plan"),
    ("agent:build", "0E8A16", "Plan exists and is sealed; an agent implements it"),
    ("human:triage", "D93F0B", "A human decides where this enters the flow"),
    ("human:info", "BFD4F2", "Waiting on the reporter to answer"),
    ("human:question", "D4C5F9", "An open question; no answer yet, nothing to build"),
    ("kind:intent", "5319E7", "Product intent; the epic indexes it"),
    ("kind:bug", "D73A4A", "A defect: something is wrong"),
    ("kind:feature", "A2EEEF", "A wanted change: new behaviour or capability"),
    ("kind:task", "C5DEF5", "A chore: upkeep with no new behaviour"),
    ("priority:urgent", "B60205", "The next claim; other work stops"),
    ("priority:high", "D93F0B", "Next after any in-flight urgent item"),
    ("priority:normal", "FBCA04", "Scheduled work"),
    ("priority:low", "C2E0C6", "Worth doing, pleasantly never"),
]

# Closed-and-later is a state, not a queue position, so it never appears on an open issue.
STATE_VOCAB = [("deferred", "6E7781", "Not now; closed with a reason")]

# The kinds a queue item can carry. kind:intent is excluded: it marks an epic, which is a
# container and never sits in the queue.
ITEM_KINDS = ("kind:bug", "kind:feature", "kind:task")

# A fourth axis, single value. Rank order is the tuple order, so `list` sorts on the
# index and the words never need a mapping table of their own.
PRIORITIES = ("priority:urgent", "priority:high", "priority:normal", "priority:low")

# Labels the tool does not own but must not flag as foreign.
GITHUB_DEFAULTS = (
    "bug",
    "enhancement",
    "documentation",
    "duplicate",
    "invalid",
    "question",
    "wontfix",
    "dependencies",
    "stale",
    "deferred",
    "good first issue",
    "help wanted",
)


def vocab_names():
    return [name for name, _color, _desc in VOCAB]


def is_vocab(name):
    return name in vocab_names()


def is_queue(name):
    return name.startswith("agent:") or name.startswith("human:")


def has_label(labels, name):
    """Whole-label match only: `agent:spec` must never satisfy a test for `agent:`."""
    return f" {name} " in f" {labels} "


def is_item_kind(name):
    return name in ITEM_KINDS


def is_priority(name):
    return name in PRIORITIES


def priority_in(labels):
    """The one value present in a label string, or '' when there is none."""
    return next((n for n in PRIORITIES if has_label(labels, n)), "")


def priority_rank(name):
    """Sort key: 0 for urgent through 3 for low. Anything else sorts last."""
    return PRIORITIES.index(name) if name in PRIORITIES else len(PRIORITIES)


def kind_in(labels):
    for name in ITEM_KINDS:
        if has_label(labels, name):
            return name
    return ""


def is_allowed(name):
    if name in GITHUB_DEFAULTS:
        return True
    extra = (os.environ.get("QUEUE_EXTRA_LABELS", "") or "").split(",")
    return name in [e for e in extra if e]


def labels_of(n):
    """Space-joined label names, or None when the read failed."""
    issue = gh.get_issue(n)
    if issue is None:
        return None
    return " ".join(l.get("name", "") for l in issue.get("labels", []))


def ensure_labels(dry):
    for name, color, desc in list(VOCAB) + list(STATE_VOCAB):
        if dry:
            print(f"would: gh label create {name}", file=sys.stderr)
            continue
        r = gh.run(["label", "create", name, "--color", color, "--description", desc, "--force"])
        if r.returncode != 0:
            errors.envfail(f"could not create or update label '{name}'")


def add_label(n, label, dry):
    gh.ghm(["issue", "edit", str(n), "--add-label", label], dry)
    if dry:
        return
    current = labels_of(n)
    if current is None:
        errors.drift(f"could not read back the labels of #{n}")
    if not has_label(current, label):
        errors.drift(f"gh refused to add '{label}' to #{n}")


def remove_label(n, label, dry):
    current = labels_of(n)
    if current is None:
        errors.drift(f"could not read the labels of #{n}")
    if not has_label(current, label):
        return
    gh.ghm(["issue", "edit", str(n), "--remove-label", label], dry)
    if dry:
        return
    if has_label(labels_of(n), label):
        errors.drift(f"'{label}' is still on #{n}")


def clear_assignees(n, dry):
    """The assignee is the claim token, so a transition has to release it."""
    issue = gh.get_issue(n)
    if issue is None:
        errors.drift(f"could not read the assignees of #{n}")
    for assignee in issue.get("assignees", []):
        login = assignee.get("login", "") if isinstance(assignee, dict) else assignee
        if not login:
            continue
        r = gh.ghm(["issue", "edit", str(n), "--remove-assignee", login], dry)
        if r is not None and r.returncode != 0:
            errors.drift(f"could not release #{n} from {login}")


def apply_queue_label(n, target, dry):
    ensure_labels(dry)
    add_label(n, target, dry)
    if dry:
        print(f"#{n} → {target} (dry run)")
        return
    current = labels_of(n)
    if current is None:
        errors.drift(f"could not read back the labels of #{n}")
    for name in vocab_names():
        if not is_queue(name) or name == target:
            continue
        if has_label(current, name):
            remove_label(n, name, dry)
    print(f"#{n} → {target}")
