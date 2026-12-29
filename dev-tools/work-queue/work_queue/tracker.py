"""The tracker seam. Callers speak in queue words; provider grammar stops in a backend."""

import importlib
import os
import re
from typing import Any, Dict, List, Optional, Protocol

from . import errors


DEFAULT = "github"
BACKENDS = {"github": "work_queue.github:GitHubTracker", "github-project": "work_queue.project:GitHubProjectTracker"}

_CACHE: Dict[str, Any] = {}


def matches(issue: Dict[str, Any], pattern: "re.Pattern[str]") -> bool:
    """True when the pattern matches the title, the body, or one label name.

    One definition for every backend: which fields a search reaches is a queue rule,
    not a provider detail. Each field is tested on its own, so an anchored pattern
    reads the same way a reader expects. Comments are out of reach on purpose.
    """
    fields = [issue.get("title") or "", issue.get("body") or ""]
    fields += [str(name) for name in (issue.get("labels") or [])]
    return any(pattern.search(field) for field in fields)


class Tracker(Protocol):
    def preflight(self) -> None: ...

    def list_issues(self, state: str = "open", label: Optional[str] = None) -> Optional[List[Dict[str, Any]]]: ...

    def open_issue_numbers(self) -> Optional[List[int]]: ...

    def search_issues(self, query: str, state: str = "open") -> Optional[List[Dict[str, Any]]]: ...

    def search_raw(self, query: str, state: str = "open", fields: str = "number,title") -> Optional[List[Dict[str, Any]]]: ...

    def search_regex(self, pattern: "re.Pattern[str]", state: str = "open", fields: str = "number,title") -> Optional[List[Dict[str, Any]]]: ...

    def get_issue(self, n: int) -> Optional[Dict[str, Any]]: ...

    def link_dependency(self, n: int, blocking: int, dry: bool) -> None: ...

    def linked_blockers(self, n: int) -> Optional[List[int]]: ...

    def link_parent(self, n: int, parent: int, dry: bool) -> None: ...

    def linked_children(self, parent: int) -> Optional[List[int]]: ...

    def linked_parent(self, n: int) -> Optional[int]: ...

    def create_issue(self, title: str, body: str, dry: bool) -> Optional[str]: ...

    def close_issue(self, n: int, reason: str, dry: bool) -> None: ...

    def reopen_issue(self, n: int, dry: bool) -> None: ...

    def set_body(self, n: int, body: str, dry: bool) -> None: ...

    def label_names(self) -> Optional[List[str]]: ...

    def ensure_label(self, name: str, color: str, desc: str, dry: bool) -> None: ...

    def delete_label(self, name: str, dry: bool) -> None: ...

    def add_label(self, n: int, label: str, dry: bool) -> None: ...

    def remove_label(self, n: int, label: str, dry: bool) -> None: ...

    def edit_labels(self, n: int, add: List[str], remove: List[str], dry: bool) -> Any: ...

    def add_assignee(self, n: int, login: str, dry: bool) -> None: ...

    def remove_assignee(self, n: int, login: str, dry: bool) -> None: ...

    def list_comments(self, n: int) -> Optional[List[Dict[str, Any]]]: ...

    def comment_bodies(self, n: int) -> Optional[List[str]]: ...

    def post_comment(self, n: int, body: str, dry: bool) -> None: ...

    def update_comment(self, cid: int, body: str, dry: bool) -> None: ...

    def get_comment_body(self, cid: int) -> Optional[str]: ...

    def login(self) -> Optional[str]: ...

    def pr_view(self, n: int) -> Optional[Dict[str, Any]]: ...

    def pr_checks(self, n: int) -> Optional[List[Dict[str, Any]]]: ...

    def default_branch(self) -> str: ...


def get(name: Optional[str] = None) -> Any:
    """The configured backend. QUEUE_TRACKER picks a name from BACKENDS; default github."""
    want = name or os.environ.get("QUEUE_TRACKER") or DEFAULT
    if want in _CACHE:
        return _CACHE[want]
    target = BACKENDS.get(want)
    if target is None:
        errors.envfail("unknown tracker '" + want + "'; known: " + ", ".join(sorted(BACKENDS)))
    module_name, _, attr = target.partition(":")
    try:
        module = importlib.import_module(module_name)
    except ImportError as exc:
        errors.envfail("could not load tracker '" + want + "': " + str(exc))
    _CACHE[want] = getattr(module, attr)()
    return _CACHE[want]
