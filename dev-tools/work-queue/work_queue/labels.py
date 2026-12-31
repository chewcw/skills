"""The label vocabulary and every label write.

This is the only module that changes a label on an issue, which is what makes the
read-back checks possible: a write that silently missed is reported, not assumed.
"""

from . import artefacts, errors, tracker

import os
import time
from datetime import datetime, timezone
from pathlib import Path

# Name, colour, description. Order matters: `init` creates them in this order.
VOCAB = [
    ("agent:spec", "FBCA04", "Scope settled; an agent writes the spec"),
    ("agent:plan", "1D76DB", "Spec passed the readiness gate; an agent writes the plan"),
    ("agent:build", "0E8A16", "Plan exists and is sealed; an agent implements it"),
    ("human:approve", "6F42C1", "A human approves the ready spec before planning"),
    ("human:triage", "D93F0B", "A human decides where this enters the flow"),
    ("human:info", "BFD4F2", "Waiting on the reporter to answer"),
    ("human:question", "D4C5F9", "An open question; no answer yet, nothing to build"),
    ("kind:epic", "5319E7", "Epic; a container that indexes its scopes"),
    ("kind:intent", "5319E7", "Old container kind; retag parents to kind:epic"),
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

# The container kind. An issue carrying it is a parent, not queue work: it carries no
# queue label, no item kind and no priority. It is the one kind that grants that
# exemption.
CONTAINER_KIND = "kind:epic"

# The old container kind. It stays in the vocabulary so init never drops a label that
# open parents still carry. It grants no exemption.
OLD_CONTAINER_KIND = "kind:intent"

# The kinds a queue item can carry. kind:epic is excluded: it marks a container, which
# never sits in the queue.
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


# The committed repo list. One label per line below the git top level.
REPO_LABELS_RELATIVE = Path(".work-queue") / "labels.txt"

_EXTRA_CACHE = {}


def repo_labels_path():
    override = (os.environ.get("QUEUE_LABELS_FILE", "") or "").strip()
    if override:
        return Path(override).expanduser()
    top = artefacts.git_top() or os.getcwd()
    return Path(top) / REPO_LABELS_RELATIVE


def _parse_repo_labels(text):
    out = []
    for line in text.splitlines():
        name = line.strip()
        if not name or name.startswith("#"):
            continue
        if name not in out:
            out.append(name)
    return out


def repo_extra_labels():
    """The committed repo list, or None when no list file exists."""
    path = repo_labels_path()
    try:
        stat = path.stat()
    except FileNotFoundError:
        return None
    except OSError:
        errors.envfail(f"could not read the repo label list at {path}")
    key = (str(path), stat.st_mtime_ns, stat.st_size)
    if key in _EXTRA_CACHE:
        return list(_EXTRA_CACHE[key])
    try:
        text = path.read_text()
    except OSError:
        errors.envfail(f"could not read the repo label list at {path}")
    parsed = _parse_repo_labels(text)
    _EXTRA_CACHE[key] = parsed
    return list(parsed)


def extra_labels():
    """The effective extra list. A repo list file replaces the env setting."""
    listed = repo_extra_labels()
    if listed is not None:
        return listed
    raw = os.environ.get("QUEUE_EXTRA_LABELS", "") or ""
    return [entry.strip() for entry in raw.split(",") if entry.strip()]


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
    return name in extra_labels()


def labels_of(n):
    """Space-joined label names, or None when the read failed."""
    issue = tracker.get().get_issue(n)
    if issue is None:
        return None
    return " ".join(issue["labels"])


def ensure_labels(dry, repair=False):
    """Create absent vocabulary labels. Repair recreates the whole vocabulary."""
    if repair:
        for name, color, desc in list(VOCAB) + list(STATE_VOCAB):
            tracker.get().ensure_label(name, color, desc, dry)
        return
    present = tracker.get().label_names()
    if present is None:
        errors.envfail("could not list the repo labels")
    for name, color, desc in list(VOCAB) + list(STATE_VOCAB):
        if name not in present:
            tracker.get().ensure_label(name, color, desc, dry)


def add_label(n, label, dry):
    tracker.get().add_label(n, label, dry)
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
    tracker.get().remove_label(n, label, dry)
    if dry:
        return
    if has_label(labels_of(n), label):
        errors.drift(f"'{label}' is still on #{n}")


def clear_assignees(n, dry, assignees=None):
    """The assignee is the claim token, so a transition has to release it.

    `assignees` is a pre-read snapshot from before the first write. The close
    path reads labels and assignees up front and passes them in, so a failed
    read writes nothing. Other callers pass nothing and keep the read here.
    """
    if assignees is None:
        issue = tracker.get().get_issue(n)
        if issue is None:
            errors.drift(f"could not read the assignees of #{n}")
        assignees = issue["assignees"]
    for login in assignees:
        if not login:
            continue
        tracker.get().remove_assignee(n, login, dry)


def assignees_of(n):
    """Assignee logins, or None when the read failed."""
    issue = tracker.get().get_issue(n)
    if issue is None:
        return None
    return list(issue["assignees"])


def claim_ttl_hours():
    """Hours a claim may stand. WORK_QUEUE_CLAIM_TTL_HOURS, default 24."""
    raw = os.environ.get("WORK_QUEUE_CLAIM_TTL_HOURS", "24")
    try:
        return float(raw)
    except ValueError:
        return 24.0


def claim_started(body):
    """The `- started:` value from a claim comment body, or ""."""
    for line in (body or "").splitlines():
        if line.startswith("- started: "):
            return line[len("- started: "):].strip()
    return ""


def claim_age_hours(started):
    """Age of an ISO UTC stamp in hours, or None when it cannot be read."""
    try:
        when = datetime.strptime(started.strip(), "%Y-%m-%dT%H:%M:%SZ")
    except ValueError:
        return None
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    return (now - when).total_seconds() / 3600.0


def _swap_poll(n, add, remove):
    """The landed labels, or None after 5 reads, 1 second apart."""
    for attempt in range(5):
        issue = tracker.get().get_issue(n)
        if issue is not None:
            landed = issue["labels"]
            if set(add) <= set(landed) and not (set(remove) & set(landed)):
                return landed
        if attempt < 4:
            time.sleep(1)
    return None


def swap_labels(n, add, remove, dry, known_labels=None):
    """One combined edit, a polled read-back, and one retry.

    `known_labels` is the pre-write label list when the caller holds one.
    It trims the edit to labels that still need to move.
    """
    if known_labels is not None:
        add = [name for name in add if name not in known_labels]
        remove = [name for name in remove if name in known_labels]
    if not add and not remove:
        return
    if dry:
        tracker.get().edit_labels(n, add, remove, True)
        return
    result = tracker.get().edit_labels(n, add, remove, False)
    if _swap_poll(n, add, remove) is not None:
        return
    result = tracker.get().edit_labels(n, add, remove, False)
    if _swap_poll(n, add, remove) is not None:
        return
    actual = labels_of(n) or "unreadable"
    code = result.returncode if result is not None else "none"
    text = ""
    if result is not None:
        lines = (result.stderr or "").strip().splitlines()
        text = lines[0] if lines else "gh printed nothing on stderr"
    errors.drift(
        f"labels on #{n} did not land: want +" + ",".join(add)
        + " -" + ",".join(remove) + f", got {actual}; gh exit {code}: {text}"
    )


def apply_queue_label(n, target, dry, known_labels=None):
    ensure_labels(dry)
    if known_labels is None:
        issue = tracker.get().get_issue(n)
        if issue is None:
            errors.drift(f"could not read back the labels of #{n}")
        known_labels = issue["labels"]
    remove = [
        name for name in vocab_names()
        if is_queue(name) and name != target and name in known_labels
    ]
    swap_labels(n, [target], remove, dry, known_labels=known_labels)
    if dry:
        print(f"#{n} → {target} (dry run)")
        return
    print(f"#{n} → {target}")
