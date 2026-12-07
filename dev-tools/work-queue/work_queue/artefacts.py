"""Readers for the files the queue keeps: specs, plans, seals, inbox captures.

The label is a cache of these files, so every path they live in is one knob.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path


PATHS_FILE = ".ai-paths"

# config key -> environment variable. The names `ai-path env` prints.
_ENV = {
    "specs": "QUEUE_SPECS_DIR",
    "plans": "QUEUE_PLANS_DIR",
    "plan_index": "QUEUE_PLAN_INDEX",
    "seal": "QUEUE_SEAL_FILE",
    "inbox": "QUEUE_INBOX_DIR",
    "intent": "AI_INTENT_DIR",
    "retros": "AI_RETROS_DIR",
    "sdd": "AI_SDD_DIR",
    "out-of-scope": "AI_OUT_OF_SCOPE_DIR",
}


def _paths_file():
    override = os.environ.get("AI_PATHS_FILE", "")
    return Path(override).expanduser() if override else Path(PATHS_FILE)


def _file_values():
    """`key = value` lines. A blank value is not a value."""
    values = {}
    try:
        text = _paths_file().read_text()
    except OSError:
        return values
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key.strip() and value.strip():
            values[key.strip()] = value.strip()
    return values


def _setting(key, default):
    from_env = os.environ.get(_ENV.get(key, ""), "")
    if from_env:
        return from_env
    return _file_values().get(key, "") or default


def specs_dir():
    return _setting("specs", ".ai/specs")


def plans_dir():
    return _setting("plans", ".ai/plans")


def plan_index_name():
    return _setting("plan_index", "00-index.md")


def seal_name():
    return _setting("seal", "SEAL.sha256")


def inbox_dir():
    return _setting("inbox", ".ai/inbox")


def sdd_dir():
    return _setting("sdd", ".ai/sdd")


def intent_dir():
    return _setting("intent", ".ai/intent")


def retros_dir():
    return _setting("retros", ".ai/retros")


def out_of_scope_dir():
    return _setting("out-of-scope", ".ai/out-of-scope")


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


def _git_roots():
    """Candidate repo roots for a display path, main worktree first."""
    top = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        capture_output=True,
        text=True,
    )
    if top.returncode != 0:
        return []
    root = top.stdout.strip()
    if not root:
        return []
    roots = []
    listed = subprocess.run(
        ["git", "-C", root, "worktree", "list", "--porcelain"],
        capture_output=True,
        text=True,
    )
    if listed.returncode == 0:
        for line in listed.stdout.splitlines():
            if line.startswith("worktree "):
                main = line[len("worktree "):].strip()
                if main and main not in roots:
                    roots.append(main)
                break
    if root not in roots:
        roots.append(root)
    return roots


def display_artefact(path):
    """The path as stored in a claim line: repo-relative when inside the checkout."""
    text = str(path)
    if not Path(text).is_absolute():
        return Path(text).as_posix()
    for root in _git_roots():
        try:
            return Path(text).relative_to(root).as_posix()
        except ValueError:
            continue
    try:
        return Path(text).relative_to(Path.cwd()).as_posix()
    except ValueError:
        pass
    return Path(text).as_posix()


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


def first_heading(text: str) -> str:
    """First Markdown heading in the text, or an empty string when it has none."""
    for line in text.splitlines():
        if re.match(r"^#{1,6} +\S", line):
            return line.strip()
    return ""
