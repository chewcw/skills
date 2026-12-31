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
from .tracker import matches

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

    def open_issue_numbers(self) -> Optional[List[int]]:
        """Open issue numbers from one lightweight list read. None when the read failed."""
        items = list_json(state="open", fields="number")
        if items is None:
            return None
        return [int(item["number"]) for item in items]

    def search_issues(self, query: str, state: str = "open") -> Optional[List[Dict[str, Any]]]:
        items = json_of([
            "issue", "list", "--limit", str(list_limit()), "--state", state, "--search", query,
            "--json", "number,state,title,body,labels,assignees,url"
        ])
        if items is None:
            return None
        _warn_if_full(items)
        return [_issue(item) for item in items]

    def search_raw(self, query: str, state: str = "open", fields: str = "number,title") -> Optional[List[Dict[str, Any]]]:
        items = json_of([
            "issue", "list", "--limit", str(list_limit()), "--state", state, "--search", query,
            "--json", fields
        ])
        if items is None:
            return None
        _warn_if_full(items)
        return items

    def search_regex(self, pattern, state="open", fields="number,title"):
        """Filter in this process, because GitHub search takes no regex.

        The records are projected from the raw list, and only the filter sees the
        flattened form. So a caller gets the same JSON shape in both match modes.
        """
        raw = list_json(state=state, fields="number,state,title,body,labels,assignees,url")
        if raw is None:
            return None
        keys = [k.strip() for k in fields.split(",") if k.strip()]
        return [{k: item.get(k) for k in keys}
                for item in raw if matches(_issue(item), pattern)]

    def get_issue(self, n: int) -> Optional[Dict[str, Any]]:
        raw = get_issue(n)
        if raw is None:
            return None
        return _issue(raw)

    def link_dependency(self, n, blocking, dry):
        """Write one blocked-by edge, then let the read-back decide.

        The id travels as a JSON integer on stdin. Sent as `-f issue_id=<n>` the
        value arrives as a string and the API answers 422. The POST exit code is
        not trusted either: a repeat answers 422 as well, so only the read-back
        tells a missing edge from a present one.
        """
        if dry:
            return
        target = issue_id(blocking)
        if target is None:
            errors.envfail(f"could not read the id of #{blocking}, so no edge was written")
        ghm(["api", "-X", "POST", issue_path(n, "/dependencies/blocked_by", QUEUE_REPO),
             "--input", "-"], dry, stdin=json.dumps({"issue_id": target}))
        after = self.linked_blockers(n)
        if after is None:
            errors.drift(f"could not read the edges of #{n}")
        if int(blocking) not in after:
            errors.drift(f"the edge #{n} blocked by #{blocking} did not land")

    def linked_blockers(self, n):
        text = out(["api", issue_path(n, "/dependencies/blocked_by", QUEUE_REPO),
                    "--jq", ".[].number"])
        if text is None:
            return None
        return [int(x) for x in text.split() if x.isdigit()]

    def link_parent(self, n, parent, dry):
        """Write one parent edge, then let the read-back decide.

        The child id travels as a JSON integer on stdin for the same
        reason as the blocked-by write. The POST outcome is not trusted
        here either. A repeat may answer 422, and a child under a second
        parent refuses to move, so only the read-back tells those cases
        apart.
        """
        if dry:
            return
        child = issue_id(n)
        if child is None:
            errors.envfail(f"could not read the id of #{n}, so no parent edge was written")
        ghm(["api", "-X", "POST", issue_path(parent, "/sub_issues", QUEUE_REPO),
             "--input", "-"], dry, stdin=json.dumps({"sub_issue_id": child}))
        after = self.linked_children(parent)
        if after is None:
            errors.drift(f"could not read the children of #{parent}")
        if int(n) not in after:
            errors.drift(
                f"#{n} is not a child of #{parent}: the write did not land, and "
                "a slice already under another parent stays where it is")

    def linked_children(self, parent):
        text = out(["api", issue_path(parent, "/sub_issues", QUEUE_REPO),
                    "--jq", ".[].number"])
        if text is None:
            return None
        return [int(x) for x in text.split() if x.isdigit()]

    def linked_parent(self, n):
        """The issue that holds `n` as a child. 0 when none, None on a failed read.

        GitHub answers 404 when an issue has no parent. That answer is the only
        zero. Any other failure must not read as "no parent", because the close
        walk would stop on a live containment edge.
        """
        r = run(["api", issue_path(n, "/parent", QUEUE_REPO), "--jq", ".number"])
        if r.returncode != 0:
            text = r.stderr or ""
            if "HTTP 404" in text or "No parent issue found" in text or "Not Found" in text:
                return 0
            return None
        text = (r.stdout or "").strip()
        return int(text) if text.isdigit() else None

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
        args = ["label", "create", name, "--color", color, "--description", desc, "--force"]
        r = run(args, retries=1)
        if r.returncode != 0:
            errors.envfail_run("could not create or update label '" + name + "'", args, r)

    def delete_label(self, name: str, dry: bool) -> None:
        ghm(["label", "delete", name, "--yes"], dry)

    def add_label(self, n: int, label: str, dry: bool) -> None:
        ghm(["issue", "edit", str(n), "--add-label", label], dry)

    def remove_label(self, n: int, label: str, dry: bool) -> None:
        ghm(["issue", "edit", str(n), "--remove-label", label], dry)

    def edit_labels(self, n: int, add: List[str], remove: List[str], dry: bool):
        if not add and not remove:
            return None
        args = ["issue", "edit", str(n)]
        if add:
            args += ["--add-label", ",".join(add)]
        if remove:
            args += ["--remove-label", ",".join(remove)]
        return ghm(args, dry)

    def add_assignee(self, n: int, login: str, dry: bool) -> None:
        ghm(["issue", "edit", str(n), "--add-assignee", login], dry)

    def remove_assignee(self, n: int, login: str, dry: bool) -> None:
        r = ghm(["issue", "edit", str(n), "--remove-assignee", login], dry)
        if r is not None and r.returncode != 0:
            errors.drift(f"could not release #{n} from {login}")

    def list_comments(self, n: int) -> Optional[List[Dict[str, Any]]]:
        args = ["api", "--paginate", issue_path(n, "/comments?per_page=100", QUEUE_REPO),
                "-q", ".[] | {id: .id, body: .body, user: .user} | @json"]
        r = run(args)
        if r.returncode != 0:
            errors.envfail_run(f"could not read the comments on #{n}", args, r)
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

    def is_bot_login(self, login: str) -> bool:
        return bool(login) and login.endswith("[bot]")

    def pr_view(self, n: int) -> Optional[Dict[str, Any]]:
        raw = pr_view(n)
        if raw is None:
            return None
        return _pr(raw)

    def pr_checks(self, n: int) -> Optional[List[Dict[str, Any]]]:
        return checks_json(n)

    def default_branch(self) -> str:
        return default_branch()


def run(args, retries=0, stdin=None):
    """Run gh and capture it. Never raises on a non-zero exit or a timeout; the caller decides.

    `retries` is the caller's judgement that repeating this call is safe, declared at the
    call site so "safe to repeat" is read in one line. The first failure is printed before
    the retry, so a transient failure leaves a record even when the retry succeeds.
    """
    argv = ["gh"] + [str(a) for a in args]

    def _once():
        try:
            return subprocess.run(argv, capture_output=True, text=True, timeout=30, input=stdin)
        except subprocess.TimeoutExpired:
            return subprocess.CompletedProcess(argv, 124, stdout="", stderr="")

    r = _once()
    attempts = 0
    while r.returncode != 0 and attempts < retries:
        errors.warn(f"retrying after gh failed (exit {r.returncode}): {' '.join(argv)}")
        for line in (r.stderr or "").rstrip("\n").splitlines():
            print(f"  {line}", file=sys.stderr)
        r = _once()
        attempts += 1
    return r


def out(args):
    """Stdout of a successful call, without the trailing newline. None on failure."""
    r = run(args)
    if r.returncode != 0:
        return None
    return r.stdout.rstrip("\n")


def ghm(args, dry, stdin=None):
    """The only path a mutating call takes, so --dry-run cannot be forgotten."""
    if dry:
        print("would: gh " + " ".join(str(a) for a in args), file=sys.stderr)
        return None
    return run(args, stdin=stdin)


def graphql(query, variables, dry=False):
    """One GraphQL call on stdin. Parsed data, or None on failure.

    Dry runs return an empty dict and call nothing. The caller reads the
    failure as None, so transport grammar stays in this module.
    """
    if dry:
        return {}
    r = run(["api", "graphql", "--input", "-"], stdin=json.dumps({"query": query, "variables": variables}))
    if r.returncode != 0:
        return None
    try:
        data = json.loads(r.stdout or "{}")
    except ValueError:
        return None
    if isinstance(data, dict) and data.get("errors"):
        return None
    return data


def need_gh():
    global QUEUE_REPO
    if shutil.which("gh") is None:
        errors.envfail("gh is not installed. Write the artefacts only.")
    args = ["auth", "status"]
    r = run(args, retries=1)
    if r.returncode != 0:
        errors.envfail_run("gh auth status did not succeed. Write the artefacts only.", args, r)
    if not QUEUE_REPO:
        args = ["repo", "view", "--json", "nameWithOwner", "--jq", ".nameWithOwner"]
        r = run(args, retries=1)
        QUEUE_REPO = r.stdout.rstrip("\n") if r.returncode == 0 else ""
        if not QUEUE_REPO:
            errors.envfail_run("no GitHub repo resolved. Write the artefacts only.", args, r)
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


def _warn_if_full(items):
    if items is not None and len(items) >= list_limit():
        errors.warn(
            f"hit the page limit ({list_limit()}); results are incomplete. "
            "Raise QUEUE_MAX_ISSUES."
        )


def list_json(state="open", labels=None, fields="number"):
    """Every `gh issue list` goes through here, so the page size is one knob."""
    args = ["issue", "list", "--limit", str(list_limit()), "--state", state, "--json", fields]
    if labels:
        args += ["--label", labels]
    items = json_of(args)
    if items is None:
        return None
    _warn_if_full(items)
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



def get_issue(n):
    """One issue as a parsed record, or None when the read failed."""
    issue = json_of(["issue", "view", str(n), "--json", "number,id,state,title,body,labels,assignees,comments,url"])
    return issue if isinstance(issue, dict) else None


def issue_id(n):
    """The tracker's numeric id for an issue, or None when it cannot be read.

    Read the REST record, not `gh issue view --json id`: that prints the GraphQL
    node id (`I_kwDO...`), and the dependency endpoint takes the number.
    """
    text = out(["api", issue_path(n, "", QUEUE_REPO), "--jq", ".id"])
    return int(text) if text and text.isdigit() else None


def issue_path(n, suffix, repo):
    """Tracker path for an issue, built from an explicitly passed repo."""
    return f"repos/{repo}/issues/{n}{suffix}"


def get_issue_comment(cid, repo=None):
    """Body of one comment, or None when the read failed."""
    return out(["api", comment_path(cid, repo), "-q", ".body"])


def get_login():
    """Login of the authenticated account, or exit 2 with gh's own words."""
    args = ["api", "user", "--jq", ".login"]
    r = run(args, retries=1)
    if r.returncode != 0:
        errors.envfail_run("cannot determine the logged-in account", args, r)
    text = r.stdout.rstrip("\n")
    return text or None


def comment_path(cid, repo=None):
    """Tracker path for one comment, built from an explicitly passed repo."""
    return f"repos/{repo or QUEUE_REPO}/issues/comments/{cid}"
