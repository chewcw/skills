#!/usr/bin/env python3
"""Shared helpers for the repo's skill-eval tooling.

No third-party imports: this repo runs its scripts with plain `python3`.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

# Directories that hold collections of skills rather than being one themselves
# are still scanned; `SKILL.md` is the actual marker, so no skip list is needed.
#
# This is a depth relative to the scan root, and it has to fit a stage layout:
# `skills/<stage>/<skill>/SKILL.md` is two parts, so three leaves room for one
# grouping level above a skill. It was 3 while skills sat at the root, which is
# why a repo that moved them under a stage folder found nothing and reported it
# as "no skills with evals" rather than as a depth problem.
MAX_SKILL_DEPTH = 3

# Roots tried, in order, when no --root is given: cwd, then `<cwd>/skills`. The
# second exists because the common layout puts skills one level down, and a
# silent empty result there is the failure this fallback removes.
SKILL_ROOTS = ("", "skills")


def find_skill_root(start: Optional[Path] = None) -> Path:
    """The first root that actually contains a SKILL.md.

    Falls back to cwd when neither does, so a caller with no skills still gets a
    sensible root to report against.
    """
    base = Path(start).resolve() if start else Path.cwd().resolve()
    for rel in SKILL_ROOTS:
        candidate = base / rel if rel else base
        if candidate.is_dir() and skill_dirs(candidate):
            return candidate
    return base


def project_root(start: Optional[Path] = None) -> Path:
    """The project whose skills are being checked.

    An explicit start is used as given. Without one, cwd is tried and then
    `<cwd>/skills`, so a repo whose skills live one level down is still found.

    Deliberately NOT resolved from this file's location. These tools ship inside
    author-skill and get symlinked into ~/.agents/skills, so they run against
    whatever project the user is standing in; walking up from here would find
    the skills-repo root instead. Defaulting to cwd keeps the tool generic;
    anywhere; the caller can still pass an explicit start.
    """
    if start:
        return Path(start).resolve()
    return find_skill_root()


# Kept for backward compatibility with earlier invocations.
repo_root = project_root


# --- frontmatter ------------------------------------------------------------


def split_frontmatter(text: str) -> tuple[Optional[str], str]:
    """Return (frontmatter, body). frontmatter is None when the file has none."""
    m = re.match(r"^---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)(.*)$", text, re.S)
    if not m:
        return None, text
    return m.group(1), m.group(2)


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _fold(block: str) -> str:
    """Fold or literal block scalar: strip common indent, join per YAML rules."""
    lines = [ln for ln in block.splitlines()]
    indents = [len(ln) - len(ln.lstrip()) for ln in lines if ln.strip()]
    cut = min(indents) if indents else 0
    kept = [ln[cut:] if ln.strip() else "" for ln in lines]
    return " ".join(part.strip() for part in kept).strip()


def parse_frontmatter(fm: str) -> Dict[str, Any]:
    """Flat YAML subset: `key: value`, `key: >`/`|` blocks, and `- item` lists.

    Deliberately not a YAML parser. These frontmatters are flat by convention,
    and a full parser would be a dependency this repo does not take.
    """
    out: Dict[str, Any] = {}
    key: Optional[str] = None
    block_indent: Optional[int] = None
    block_lines: List[str] = []

    def flush() -> None:
        nonlocal block_lines, block_indent, key
        if key is not None and block_indent is not None:
            out[key] = _fold("\n".join(block_lines))
        block_lines, block_indent = [], None

    for raw in fm.splitlines():
        if not raw.strip():
            if block_indent is not None:
                block_lines.append("")
            continue
        indent = len(raw) - len(raw.lstrip())

        if block_indent is not None and indent > block_indent:
            block_lines.append(raw)
            continue
        flush()

        stripped = raw.strip()
        if stripped.startswith("#"):
            continue
        if stripped.startswith("- "):
            if isinstance(out.get(key), list):
                out[key].append(_unquote(stripped[2:]))
            continue
        if ":" not in raw:
            continue
        name, _, value = raw.partition(":")
        key = name.strip()
        value = value.strip()
        if value in (">", "|", ">-", "|-", ">+", "|+"):
            block_indent = indent
            block_lines = []
            continue
        if value == "":
            out[key] = []
        else:
            out[key] = _unquote(value)

    flush()
    return out


def read_skill(skill_dir: Path) -> Dict[str, Any]:
    """Parse one SKILL.md. Never raises: callers report on missing fields."""
    path = skill_dir / "SKILL.md"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        return {"dir": skill_dir, "error": f"cannot read SKILL.md: {exc}", "meta": {}}
    fm, _ = split_frontmatter(text)
    if fm is None:
        return {"dir": skill_dir, "error": "SKILL.md has no frontmatter", "meta": {}}
    return {"dir": skill_dir, "error": None, "meta": parse_frontmatter(fm)}


def skill_dirs(root: Path, include: Optional[List[str]] = None) -> List[Path]:
    """Every directory holding a SKILL.md, at most MAX_SKILL_DEPTH deep."""
    found: List[Path] = []
    for path in sorted(root.rglob("SKILL.md")):
        rel = path.parent.relative_to(root)
        if len(rel.parts) > MAX_SKILL_DEPTH:
            continue
        if ".git" in rel.parts or "node_modules" in rel.parts:
            continue
        if include and not any(
            str(rel) == inc or str(rel).startswith(f"{inc}/") for inc in include
        ):
            continue
        found.append(path.parent)
    return found


# --- evals files ------------------------------------------------------------


def load_json(path: Path) -> tuple[Optional[Any], Optional[str]]:
    if not path.exists():
        return None, "missing"
    try:
        return json.loads(path.read_text(encoding="utf-8")), None
    except (OSError, json.JSONDecodeError) as exc:
        return None, str(exc)


def is_placeholder(text: str) -> bool:
    """TODO/FIXME scaffolds pass shape checks but mean the author is not done."""
    return bool(re.search(r"\bTODO\b|\bFIXME\b|\bTBD\b|\bPLACEHOLDER\b", text, re.I))


ROSTER_LIMIT = 1024  # what most harnesses put in the always-in-context list


def roster_entry(meta: Dict[str, Any]) -> str:
    name = meta.get("name", "?")
    desc = str(meta.get("description", "")).strip()
    if len(desc) > ROSTER_LIMIT:
        desc = desc[: ROSTER_LIMIT - 3] + "..."
    return f"- {name}: {desc}"
