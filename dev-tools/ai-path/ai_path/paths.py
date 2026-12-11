"""Where each artefact kind lives: one table, one resolver.

A skill asks this module for a directory instead of naming one, so a repository
that keeps its artefacts somewhere else edits one file and no skill changes.
"""

import os
import subprocess
from pathlib import Path

from . import config

PLAN_INDEX = "00-index.md"
SEAL = "SEAL.sha256"

# kind -> (default directory, who writes it, who reads it)
KINDS = {
    "specs": (".ai/specs", "grill-to-spec, spec-from-issue", "work-queue move --spec, writing-plans"),
    "plans": (".ai/plans", "writing-plans", "work-queue move --plan, executing-plans"),
    "sdd": (".ai/sdd", "subagent-driven-development", "subagent-driven-development"),
    "inbox": (".ai/inbox", "capture", "work-queue promote, triage"),
    "inline": (".ai/inline", "entry gate in test-driven-development", "the author session; a later filed spec may absorb it"),
    "evidence": (".ai/evidence", "demo-evidence", "ship, which attaches it to the pull request"),
    "intent": (".ai/intent", "intent-to-scopes", "grill-to-spec, spec-from-issue"),
    "retros": (".ai/retros", "retrospective", "intent-to-scopes"),
    "out-of-scope": (".ai/out-of-scope", "work-queue close", "triage"),
    "mockups": (".ai/mockups", "design-mockups", "the human"),
    "research": (".ai/research", "research-and-report", "the human"),
    "ideas": (".ai/ideas", "idea-refine", "the human"),
    "roadmap": ("docs/roadmap", "project-roadmap", "the human"),
    "plan-pack": ("docs/plan", "master-plan", "the receiving team"),
    "decisions": ("docs/decisions", "documentation-and-adrs", "grill-to-spec, spec-from-issue, writing-plans, code-review"),
    "study": (".study", "study-codebase", "the human"),
    "scratch": ("/tmp", "triage, executing-plans, code-review, dual-blind-review", "the tool that wrote it"),
}


def kind_names():
    return sorted(KINDS)


def default_dir(kind):
    return KINDS[kind][0]


def git_root(start=None):
    """Top level of the checkout that holds `start`. Empty when there is none."""
    result = subprocess.run(
        ["git", "-C", str(start or Path.cwd()), "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return ""
    return result.stdout.strip()


def main_worktree(root):
    """The main checkout. The first `worktree` line of the porcelain listing."""
    result = subprocess.run(
        ["git", "-C", str(root), "worktree", "list", "--porcelain"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return ""
    for line in result.stdout.splitlines():
        if line.startswith("worktree "):
            return line[len("worktree "):].strip()
    return ""


def _is_our_artefact_dir(path):
    """A relative path under .ai/ is gitignored, so one copy serves every worktree."""
    parts = Path(path).parts
    return not Path(path).is_absolute() and parts[:1] == (".ai",)


def directory(project, kind, name="", shared=True):
    """Absolute directory for a kind. Creates nothing."""
    if kind == "scratch":
        path = Path(os.environ.get("TMPDIR") or default_dir(kind))
        return path / name if name else path
    configured = config.settings(project).get(kind, default_dir(kind))
    base = Path(project.root) if project is not None else Path.cwd()
    if shared and _is_our_artefact_dir(configured):
        base = Path(main_worktree(project.root) or project.root)
    path = Path(configured)
    path = path if path.is_absolute() else base / path
    return path / name if name else path
