"""Every call to `gh` goes through this module.

The transport is the `gh` CLI, not the REST API: authentication is already solved
there, and the test suite proves the tool by putting a fake `gh` on PATH.
"""

import json
import os
import shutil
import subprocess
import sys

QUEUE_REPO = os.environ.get("GH_REPO", "")


def die(msg):
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(1)


def envfail(msg):
    print(f"error: {msg}", file=sys.stderr)
    raise SystemExit(2)


def drift(msg):
    print(f"drift: {msg}", file=sys.stderr)
    raise SystemExit(3)


def warn(msg):
    print(f"warn: {msg}", file=sys.stderr)


def run(args):
    """Run gh and capture it. Never raises on a non-zero exit; the caller decides."""
    return subprocess.run(["gh"] + [str(a) for a in args], capture_output=True, text=True, timeout=30)


def out(args):
    """Stdout of a successful call, without the trailing newline. None on failure."""
    try:
        r = run(args)
    except subprocess.TimeoutExpired:
        return None
    if r.returncode != 0:
        return None
    return r.stdout.rstrip("\n")


def ghm(args, dry):
    """The only path a mutating call takes, so --dry-run cannot be forgotten."""
    if dry:
        print("would: gh " + " ".join(str(a) for a in args), file=sys.stderr)
        return None
    return run(args)


def need_gh():
    global QUEUE_REPO
    if shutil.which("gh") is None:
        envfail("gh is not installed. Write the artefacts only.")
    if run(["auth", "status"]).returncode != 0:
        envfail("gh is not authenticated. Write the artefacts only.")
    if not QUEUE_REPO:
        QUEUE_REPO = out(["repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"])
        if not QUEUE_REPO:
            envfail("no GitHub repo resolved. Write the artefacts only.")
    return QUEUE_REPO


def json_of(args):
    """Parse a gh call that returns JSON. The parsed value, or None on failure."""
    r = run(args)
    if r.returncode != 0:
        return None
    try:
        return json.loads(r.stdout or "[]")
    except ValueError:
        return None


def list_limit():
    try:
        return int(os.environ.get("QUEUE_MAX_ISSUES") or 800)
    except ValueError:
        return 800


def list_json(state="open", labels=None, fields="number"):
    """Every `gh issue list` goes through here, so the page size is one knob."""
    args = ["issue", "list", "--limit", str(list_limit()), "--state", state, "--json", fields]
    if labels:
        args += ["--label", labels]
    items = json_of(args)
    if items is None:
        return None
    if len(items) >= list_limit():
        warn(
            f"hit the page limit ({list_limit()}); results are incomplete. "
            "Raise QUEUE_MAX_ISSUES."
        )
    return items


def checks_json(pr):
    """One poll of `gh pr checks`: a list of dicts with bucket, name, link."""
    return json_of(["pr", "checks", str(pr), "--json", "bucket,name,link"])


def pr_view(pr):
    """One pull request as a parsed record, or None when the read failed."""
    data = json_of(["pr", "view", str(pr), "--json", "number,state,headRefName,baseRefName,mergedAt"])
    return data if isinstance(data, dict) else None


def default_branch():
    """The repo's default branch name, or "" when it cannot be read."""
    return out(["repo", "view", "--json", "defaultBranchRef", "--jq", ".defaultBranchRef.name"]) or ""


def detect_harness():
    """Coding-agent markers, first match wins. Lives in the CLI layer; kept here
    as a thin alias so callers move one at a time."""
    from . import cli
    return cli.detect_harness()


def get_issue(n):
    """One issue as a parsed record, or None when the read failed."""
    issue = json_of(["issue", "view", str(n), "--json", "number,title,body,labels,assignees,comments"])
    return issue if isinstance(issue, dict) else None


def get_issue_body(n):
    """Body text for an issue, or None when the read failed."""
    issue = get_issue(n)
    if issue is None:
        return None
    return issue.get("body") or ""


def get_issue_comments(n):
    """Comment bodies for an issue, oldest first, or None when the read failed."""
    issue = get_issue(n)
    if issue is None:
        return None
    bodies = []
    for comment in issue.get("comments", []) or []:
        if isinstance(comment, dict):
            bodies.append(comment.get("body") or "")
        else:
            bodies.append(str(comment))
    return bodies


def issue_path(n, suffix, repo):
    """Tracker path for an issue, built from an explicitly passed repo."""
    return f"repos/{repo}/issues/{n}{suffix}"


def get_comments(n, repo=None):
    """Comment records for an issue, or None when the read failed.

    Keeps the paginated API read the claim path always used, parsing the
    one-JSON-per-line shape here instead of in the caller."""
    r = run(["api", "--paginate", issue_path(n, "/comments?per_page=100", repo or QUEUE_REPO),
             "-q", ".[] | {id: .id, body: .body, user: .user} | @json"])
    if r.returncode != 0:
        return None
    comments = []
    for line in r.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            comment = json.loads(line)
        except ValueError:
            return None
        if not isinstance(comment, dict):
            return None
        comments.append(comment)
    return comments


def get_issue_comment(cid, repo=None):
    """Body of one comment, or None when the read failed."""
    return out(["api", comment_path(cid, repo), "-q", ".body"])


def get_login():
    """Login of the authenticated account, or None when the read failed."""
    return out(["api", "user", "--jq", ".login"])


def get_label_names(limit=500):
    """Label names in the repo, or None when the read failed."""
    text = out(["label", "list", "--limit", str(limit), "--json", "name", "--jq", "[.[].name] | .[]"])
    if text is None:
        return None
    return text.split("\n") if text else []


def comment_path(cid, repo=None):
    """Tracker path for one comment, built from an explicitly passed repo."""
    return f"repos/{repo or QUEUE_REPO}/issues/comments/{cid}"


def snapshot_all():
    """Every issue with number, state, and labels, or None on failure."""
    return list_json(state="all", fields="number,state,labels")
