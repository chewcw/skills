#!/usr/bin/env python3
"""Keep every skill's tool reference on the released version.

One table owns the distribution name, the module that holds the version, and the command
a skill calls. Rewriting the install reference and the `compatibility:` value that depends
on it is then one command, not sixteen hand edits.

  python3 scripts/bump_tool_ref.py              rewrite in place
  python3 scripts/bump_tool_ref.py --check      exit 1 when a skill is out of date
  python3 scripts/bump_tool_ref.py --audit      exit 1 on a stale reference or version
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

DEFAULT_ROOT = Path(__file__).resolve().parent.parent

# (distribution on PyPI, console script, package dir, module holding __version__)
TOOLS = [
    ("chewcw-work-queue", "work-queue", "dev-tools/work-queue", "work_queue"),
    ("chewcw-ai-path", "ai-path", "dev-tools/ai-path", "ai_path"),
]

# `uv tool install "git+..."` inline or indented. The argument is quoted or a bare token.
INSTALL_RE = re.compile(r'uv tool install (?:"[^"]*"|[^\s`]+)')
COMPAT_RE = re.compile(r"^compatibility: .*$")
VERSION_RE = re.compile(r'^__version__ = "([^"]+)"', re.M)


def load(root):
    """[(dist, cmd, version)] read from each package's __init__.py."""
    out = []
    for dist, cmd, pkg, module in TOOLS:
        text = (root / pkg / module / "__init__.py").read_text()
        found = VERSION_RE.search(text)
        if not found:
            sys.exit(f"error: no __version__ in {pkg}/{module}/__init__.py")
        out.append((dist, cmd, found.group(1)))
    return out


def compat_line(tools):
    """The whole `compatibility:` value for the tools one skill references."""
    need = " and ".join(f"{cmd} {ver.rsplit('.', 1)[0]}.x" for _, cmd, ver in tools)
    how = " && ".join(f"uv tool install {dist}=={ver}" for dist, _, ver in tools)
    return f"Requires {need} on PATH. Install with {how}"


def rewrite(text, tools):
    """(new text, tools this file references). Idempotent: a rewritten line matches nothing."""
    used = []

    def one(match):
        arg = match.group(0)
        for dist, cmd, ver in tools:
            if cmd in arg or dist in arg:
                if (dist, cmd, ver) not in used:
                    used.append((dist, cmd, ver))
                return f"uv tool install {dist}=={ver}"
        return arg

    lines = INSTALL_RE.sub(one, text).split("\n")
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

    tools = load(root)
    known = {ver for _, _, ver in tools}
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
            if "git+https" in line or "git+ssh" in line or "#subdirectory=" in line:
                stale += 1
                print(f"{rel}:{n}: leftover git reference")
            for seen in set(re.findall(r"==(\d+\.\d+\.\d+)", line)):
                if seen not in known:
                    stale += 1
                    print(f"{rel}:{n}: unknown version {seen}")

    if mode == "write":
        print(f"{drift} file(s) updated")
        return 0
    return 1 if (drift or stale) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
