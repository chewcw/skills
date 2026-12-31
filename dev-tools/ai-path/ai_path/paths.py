"""Where each artefact kind lives: one table, one resolver.

A skill asks this module for a directory instead of naming one, so a repository
that keeps its artefacts somewhere else edits one file and no skill changes.
"""

import subprocess
from pathlib import Path

PLAN_INDEX = "00-index.md"
SEAL = "SEAL.sha256"

# kind -> (default directory, who writes it, who reads it)
KINDS = {
    "specs": (".ai/specs", "grill-to-spec, spec-from-issue, spec-to-issue", "work-queue move --spec, writing-plans"),
    "plans": (".ai/plans", "writing-plans", "work-queue move --plan, executing-plans"),
    "sdd": (".ai/sdd", "subagent-driven-development", "subagent-driven-development"),
    "inbox": (".ai/inbox", "capture", "work-queue promote, triage"),
    "inline": (".ai/inline", "entry gate in test-driven-development", "the author session; a later filed spec may absorb it"),
    "evidence": (".ai/evidence", "demo-evidence, arena", "ship, which attaches it to the pull request"),
    "intent": (".ai/intent", "intent-to-scopes", "grill-to-spec, spec-from-issue"),
    "retros": (".ai/retros", "retrospective", "intent-to-scopes"),
    "releases": (".ai/releases", "release", "the human"),
    "out-of-scope": (".ai/out-of-scope", "work-queue close, work-queue record-out-of-scope", "triage"),
    "mockups": (".ai/mockups", "design-mockups", "the human"),
    "brainstorm": (".ai/brainstorm", "grill-to-spec, architect", "grill-to-spec"),
    "candidate-constraints": (".ai/candidate-constraints", "architect", "architecture-fitness"),
    "fitness-functions": (".ai/fitness-functions", "architecture-fitness", "architecture-fitness"),
    "research": (".ai/research", "research-and-report", "the human"),
    "ideas": (".ai/ideas", "idea-refine", "the human"),
    "roadmap": ("docs/roadmap", "project-roadmap", "the human"),
    "plan-pack": ("docs/plan", "master-plan", "master-plan, pack-to-issues"),
    "decisions": (".ai/decisions", "documentation-and-adrs", "grill-to-spec, spec-from-issue, writing-plans, code-review"),
    "glossary": ("docs/glossary", "glossary", "grill-to-spec, spec-from-issue, writing-plans, executing-plans, subagent-driven-development, code-review, documentation-and-adrs, intent-to-scopes, master-plan, spec-to-issue"),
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
