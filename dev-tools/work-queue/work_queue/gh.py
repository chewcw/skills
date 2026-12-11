"""Every call to `gh` goes through this module.

The transport is the `gh` CLI, not the REST API: authentication is already solved
there, and the test suite proves the tool by putting a fake `gh` on PATH.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from typing import Any, Dict, List, Optional

from . import errors

QUEUE_REPO = os.environ.get("GH_REPO", "")


STATES = {"OPEN": "open", "CLOSED": "closed", "MERGED": "merged"}
CLOSE_REASONS = {"done": "completed", "wontfix": "not planned", "dup": "duplicate", "deferred": "not planned"}


def _issue(raw):
    """A gh issue record as the queue's Issue: names and logins flattened, state lowercase."""
    return {
        "number": raw["number"],
        "state": STATES.get(raw.get("state", ""), "open"),
        "title": raw.get("title") or "",
        "body": raw.get("body") or "",
        "labels": [l["name"] for l in raw.get("labels") or []],
        "assignees": [a["login"] for a in raw.get("assignees") or []],
        "url": raw.get("url") or "",
    }


def _pr(raw):
    return {
        "number": raw.get("number", 0),
        "state": STATES.get(raw.get("state", ""), "open"),
        "head": raw.get("headRefName") or "",
        "base": raw.get("baseRefName") or "",
    }


def _comment(raw):
    return {
        "id": raw["id"],
        "body": raw.get("body") or "",
        "user": raw["user"]["login"],
    }


class GitHubTracker:
    """GitHub CLI backend for the tracker protocol."""

    def preflight(self) -> None:
        need_gh()

    def list_issues(self, state: str = "open", label: Optional[str] = None) -> Optional[List[Dict[str, Any]]]:
        items = list_json(state=state, labels=label, fields="number,state,title,body,labels,assignees,url")
        if items is None:
            return None
        return [_issue(item) for item in items]

    def search_issues(self, query: str, state: str = "open") -> Optional[List[Dict[str, Any]]]:
        items = json_of([
            "issue", "list", "--limit", str(list_limit()), "--state", state, "--search", query,
            "--json", "number,state,title,body,labels,assignees,url"
        ])
        if items is None:
            return None
        if len(items) >= list_limit():
            errors.warn(
                f"hit the page limit ({list_limit()}); results are incomplete. "
                "Raise QUEUE_MAX_ISSUES."
            )
        return [_issue(item) for item in items]

    def search_raw(self, query: str, state: str = "open", fields: str = "number,title") -> Optional[List[Dict[str, Any]]]:
        items = json_of([
            "issue", "list", "--limit", str(list_limit()), "--state", state, "--search", query,
            "--json", fields
        ])
        if items is None:
            return None
        if len(items) >= list_limit():
            errors.warn(
                f"hit the page limit ({list_limit()}); results are incomplete. "
                "Raise QUEUE_MAX_ISSUES."
            )
        return items

    def get_issue(self, n: int) -> Optional[Dict[str, Any]]:
        raw = get_issue(n)
        if raw is None:
            return None
        return _issue(raw)

    def create_issue(self, title: str, body: str, dry: bool) -> Optional[str]:
        if dry:
            print("would: gh issue create --title " + title + " --body-file <tmp>", file=sys.stderr)
            return ""
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as handle:
            handle.write(body)
            tmp = handle.name
        url = out(["issue", "create", "--title", title, "--body-file", tmp])
        os.unlink(tmp)
        if not url:
            return None
        num = url.rstrip("/").split("/")[-1]
        if not num.isdigit():
            errors.die("could not read an issue number from: " + url)
        return num

    def close_issue(self, n: int, reason: str, dry: bool) -> None:
        ghm(["issue", "close", str(n), "--reason", CLOSE_REASONS[reason]], dry)

    def reopen_issue(self, n: int, dry: bool) -> None:
        r = ghm(["issue", "reopen", str(n)], dry)
        if r is not None and r.returncode != 0:
            errors.drift(f"could not reopen #{n}")

    def set_body(self, n: int, body: str, dry: bool) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as handle:
            handle.write(body)
            tmp = handle.name
        ghm(["issue", "edit", str(n), "--body-file", tmp], dry)
        os.unlink(tmp)

    def label_names(self) -> Optional[List[str]]:
        text = out(["label", "list", "--json", "name", "--jq", "[.[].name] | .[]"])
        if text is None:
            return None
        return text.split("\n") if text else []

    def ensure_label(self, name: str, color: str, desc: str, dry: bool) -> None:
        if dry:
            print(f"would: gh label create {name}", file=sys.stderr)
            return
        r = ghm(["label", "create", name, "--color", color, "--description", desc, "--force"], dry)
        if r is not None and r.returncode != 0:
            errors.envfail("could not create or update label '" + name + "'")

    def delete_label(self, name: str, dry: bool) -> None:
        ghm(["label", "delete", name, "--yes"], dry)

    def add_label(self, n: int, label: str, dry: bool) -> None:
        ghm(["issue", "edit", str(n), "--add-label", label], dry)

    def remove_label(self, n: int, label: str, dry: bool) -> None:
        ghm(["issue", "edit", str(n), "--remove-label", label], dry)

    def add_assignee(self, n: int, login: str, dry: bool) -> None:
        ghm(["issue", "edit", str(n), "--add-assignee", login], dry)

    def remove_assignee(self, n: int, login: str, dry: bool) -> None:
        r = ghm(["issue", "edit", str(n), "--remove-assignee", login], dry)
        if r is not None and r.returncode != 0:
            errors.drift(f"could not release #{n} from {login}")

    def list_comments(self, n: int) -> Optional[List[Dict[str, Any]]]:
        r = run(["api", "--paginate", issue_path(n, "/comments?per_page=100", QUEUE_REPO),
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
            comments.append(_comment(comment))
        return comments

    def comment_bodies(self, n: int) -> Optional[List[str]]:
        raw = get_issue(n)
        if raw is None:
            return None
        bodies = []
        for comment in raw.get("comments", []) or []:
            if isinstance(comment, dict):
                bodies.append(comment.get("body") or "")
            else:
                bodies.append(str(comment))
        return bodies

    def post_comment(self, n: int, body: str, dry: bool) -> None:
        with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False) as handle:
            handle.write(body)
            tmp = handle.name
        ghm(["issue", "comment", str(n), "--body-file", tmp], dry)
        os.unlink(tmp)

    def update_comment(self, cid: int, body: str, dry: bool) -> None:
        ghm(["api", "-X", "PATCH", comment_path(cid), "-f", "body=" + body], dry)

    def get_comment_body(self, cid: int) -> Optional[str]:
        return get_issue_comment(cid)

    def login(self) -> Optional[str]:
        return get_login()

    def pr_view(self, n: int) -> Optional[Dict[str, Any]]:
        raw = pr_view(n)
        if raw is None:
            return None
        return _pr(raw)

    def pr_checks(self, n: int) -> Optional[List[Dict[str, Any]]]:
        return checks_json(n)

    def default_branch(self) -> str:
        return default_branch()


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
        errors.envfail("gh is not installed. Write the artefacts only.")
    if run(["auth", "status"]).returncode != 0:
        errors.envfail("gh is not authenticated. Write the artefacts only.")
    if not QUEUE_REPO:
        QUEUE_REPO = out(["repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"])
        if not QUEUE_REPO:
            errors.envfail("no GitHub repo resolved. Write the artefacts only.")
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
        errors.warn(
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
