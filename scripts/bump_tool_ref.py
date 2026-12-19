#!/usr/bin/env python3
"""Keep every skill's tool reference in one canonical form.

One table owns the distribution name and the command a skill calls. Rewriting the install
reference, and the `compatibility:` value that depends on it, is then one command, not
fifteen hand edits.

  python3 scripts/bump_tool_ref.py              rewrite in place
  python3 scripts/bump_tool_ref.py --check      exit 1 when a skill is out of date
  python3 scripts/bump_tool_ref.py --audit      exit 1 on a stale reference
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parent.parent

# (distribution on PyPI, console script)
TOOLS = [
    ("chewcw-work-queue", "work-queue"),
    ("chewcw-ai-path", "ai-path"),
    ("chewcw-artefact", "artefact"),
    ("chewcw-skill-msg", "skill-msg"),
    ("chewcw-ste-lint", "ste-lint"),
]

# The two forms a skill uses to reach a tool: `uv tool install X` and `uvx --from X`.
# The argument is quoted or a bare token, and either form may sit inline.
REF_RE = re.compile(r'(?P<lead>uv tool install |uvx --from )(?P<arg>"[^"]*"|[^\s`]+)')
# Text that tells a reader to install from a git remote. The tools ship from PyPI.
STALE_REF_RE = re.compile(r"git\+ssh|git\+https|dev-tools\.git|#subdirectory=")
# The checker and its fixture name these strings by necessity.
AUDIT_ALLOW = {"scripts/bump_tool_ref.py", "scripts/test_bump_tool_ref.sh"}
AUDIT_SKIP_DIRS = {".git", ".ai", ".pi", ".freebuff", "node_modules", "__pycache__",
                   ".venv", "dist", "build", ".worktrees"}
AUDIT_SUFFIXES = {".md", ".yml", ".yaml", ".toml", ".sh", ".py", ".json", ".cfg", ".txt"}
COMPAT_RE = re.compile(r"^compatibility: .*$")
PIN_RE = re.compile(r"chewcw-(?:work-queue|ai-path|artefact|skill-msg|ste-lint)==\d")


def compat_line(tools):
    """The whole `compatibility:` value for the tools one skill references."""
    need = " and ".join(cmd for _, cmd in tools)
    how = " && ".join(f"uvx --from {dist}@latest {cmd}" for dist, cmd in tools)
    return f"Requires {need} on PATH or via uvx. Run with {how}"


def rewrite(text, tools):
    """(new text, tools this file references). Idempotent: a rewritten line matches nothing."""
    used = []

    def one(match):
        arg = match.group("arg")
        for dist, cmd in tools:
            if cmd in arg or dist in arg:
                if (dist, cmd) not in used:
                    used.append((dist, cmd))
                return f'{match.group("lead")}{dist}@latest'
        return match.group(0)

    lines = REF_RE.sub(one, text).split("\n")
    if not used:
        return "\n".join(lines), used
    want = "compatibility: " + compat_line(used)
    for i, line in enumerate(lines):
        if COMPAT_RE.match(line):
            lines[i] = want
            break
    else:
        try:
            lines.insert(lines.index("---", 1), want)   # second `---` closes the frontmatter
        except ValueError:
            pass
    return "\n".join(lines), used


def stale_refs(root):
    """Lines outside the allowlist that still name a git remote."""
    hits = []
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if not path.is_file() or path.suffix not in AUDIT_SUFFIXES:
            continue
        if rel.as_posix() in AUDIT_ALLOW:
            continue
        if any(part in AUDIT_SKIP_DIRS for part in rel.parts):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if STALE_REF_RE.search(line):
                hits.append(f"{rel}:{n}: installs from a git remote; use the PyPI distribution")
    return hits


def main(argv):
    root, mode, rest = DEFAULT_ROOT, "write", list(argv)
    while rest:
        arg = rest.pop(0)
        if arg == "--root" and rest:
            root = Path(rest.pop(0)).resolve()
        elif arg in ("--check", "--audit"):
            mode = arg.lstrip("-")
        else:
            sys.exit(f"error: unknown argument {arg}")

    tools = TOOLS
    drift = stale = 0
    for path in sorted(root.glob("skills/**/SKILL.md")):
        rel = path.relative_to(root)
        text = path.read_text()
        new, _ = rewrite(text, tools)
        if new != text:
            drift += 1
            print(f"{rel}: drift")
            if mode == "write":
                path.write_text(new)
        if mode != "audit":
            continue
        for n, line in enumerate(new.split("\n"), 1):
            if PIN_RE.search(line):
                stale += 1
                print(f"{rel}:{n}: pins a version; use @latest")

    if mode == "audit":
        for hit in stale_refs(root):
            stale += 1
            print(hit)

    if mode == "write":
        print(f"{drift} file(s) updated")
        return 0
    return 1 if (drift or stale) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
