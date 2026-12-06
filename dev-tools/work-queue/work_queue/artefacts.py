"""Readers for the files the queue keeps: specs, plans, seals, inbox captures.

The label is a cache of these files, so every path they live in is one knob.
"""

import os
import shutil
import subprocess
from pathlib import Path


def _env(name, default):
    value = os.environ.get(name)
    return value if value else default


def specs_dir():
    return _env("QUEUE_SPECS_DIR", ".ai/specs")


def plans_dir():
    return _env("QUEUE_PLANS_DIR", ".ai/plans")


def plan_index_name():
    return _env("QUEUE_PLAN_INDEX", "00-index.md")


def seal_name():
    return _env("QUEUE_SEAL_FILE", "SEAL.sha256")


def inbox_dir():
    return _env("QUEUE_INBOX_DIR", ".ai/inbox")


def frontmatter_field(path, key):
    """Value of `key` in a leading --- block, trimmed. Empty when absent."""
    try:
        lines = Path(path).read_text().splitlines()
    except OSError:
        return ""
    if not lines or lines[0].strip() != "---":
        return ""
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if ":" not in line:
            continue
        name, value = line.split(":", 1)
        if name == key:
            return value.strip()
    return ""


def _numbered_files(pattern):
    for path in sorted(Path().glob(pattern)):
        if not path.is_file():
            continue
        issue = frontmatter_field(path, "issue")
        if not issue or issue == "0":
            continue
        yield issue, path


def spec_index():
    """(issue, path, status) for every spec file that names an issue."""
    out = []
    pattern = f"{specs_dir()}/*.md"
    for issue, path in _numbered_files(pattern):
        out.append((issue, str(path), frontmatter_field(path, "status") or "unknown"))
    return out


def plan_index():
    """(issue, plan directory) for every plan index that names an issue."""
    pattern = f"{plans_dir()}/*/{plan_index_name()}"
    return [(issue, str(path.parent)) for issue, path in _numbered_files(pattern)]


def spec_path_for(n):
    for issue, path, _status in spec_index():
        if issue == str(n):
            return path
    return ""


def plan_dir_for(n):
    for issue, path in plan_index():
        if issue == str(n):
            return path
    return ""


def seal_tool():
    """sha256sum on GNU, shasum -a 256 on macOS. An override makes the choice testable."""
    override = os.environ.get("QUEUE_SEAL_TOOL")
    if override:
        return override.split()
    if shutil.which("sha256sum"):
        return ["sha256sum"]
    if shutil.which("shasum"):
        return ["shasum", "-a", "256"]
    return []


def seal_ok(plan_dir):
    if not plan_dir:
        return False
    directory = Path(plan_dir)
    tool = seal_tool()
    if not tool or not shutil.which(tool[0]):
        return False
    if not (directory / seal_name()).is_file():
        return False
    r = subprocess.run(
        tool + ["-c", seal_name()],
        cwd=str(directory),
        capture_output=True,
        text=True,
    )
    return r.returncode == 0


def body_without_frontmatter(path):
    """Every line after the leading --- block, and nothing before it."""
    try:
        lines = Path(path).read_text().splitlines(keepends=True)
    except OSError:
        return ""
    if not lines or lines[0].strip() != "---":
        return "".join(lines)
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            return "".join(lines[i + 1 :])
    return "".join(lines)
