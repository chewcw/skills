"""Readers for the files the queue keeps: specs, plans, seals, inbox captures.

Locations come from `ai-path env` when it runs, so ai-path stays the one owner
of the map. The table below is the fallback for a run with neither `ai-path`
nor `uvx`; there, and only there, the queue resolves locations itself, and a
relative directory is anchored at the git root.
"""

import os
import re
import shutil
import subprocess
from pathlib import Path


# config key -> (environment variable, default). Fallback for a run with
# neither ai-path nor uvx on PATH.
_TABLE = {
    "specs": ("QUEUE_SPECS_DIR", ".ai/specs"),
    "plans": ("QUEUE_PLANS_DIR", ".ai/plans"),
    "plan_index": ("QUEUE_PLAN_INDEX", "00-index.md"),
    "seal": ("QUEUE_SEAL_FILE", "SEAL.sha256"),
    "inbox": ("QUEUE_INBOX_DIR", ".ai/inbox"),
    "sdd": ("AI_SDD_DIR", ".ai/sdd"),
    "intent": ("AI_INTENT_DIR", ".ai/intent"),
    "retros": ("AI_RETROS_DIR", ".ai/retros"),
    "out-of-scope": ("AI_OUT_OF_SCOPE_DIR", ".ai/out-of-scope"),
}

_DIR_KEYS = {"specs", "plans", "inbox", "sdd", "intent", "retros", "out-of-scope"}

_ENV_MAP = None


def _ai_path_env():
    """The KEY=value map from `ai-path env`, cached once per process. Empty when
    no `ai-path` runs: bare name first, then uvx, then the fallback."""
    global _ENV_MAP
    if _ENV_MAP is not None:
        return _ENV_MAP
    for prefix in ([], ["uvx", "--from", "chewcw-ai-path@latest"]):
        try:
            result = subprocess.run(prefix + ["ai-path", "env"], capture_output=True, text=True)
        except OSError:
            continue
        if result.returncode == 0:
            _ENV_MAP = dict(
                line.split("=", 1) for line in result.stdout.splitlines() if "=" in line
            )
            break
    else:
        _ENV_MAP = {}
    return _ENV_MAP


def _file_values():
    """`key = value` lines from .ai-paths at the cwd, for the fallback only."""
    values = {}
    try:
        text = Path(os.environ.get("AI_PATHS_FILE", ".ai-paths")).expanduser().read_text()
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


def _anchor(value):
    """Absolute path for a relative fallback value. Main worktree first, cwd when
    not in a repo — the same place the writer puts a shared .ai directory."""
    roots = _git_roots()
    base = Path(roots[0]) if roots else Path.cwd()
    return (base / value).as_posix()


def resolved(key, default):
    """The location for a config key. Directory keys come back absolute.

    Delegates to `ai-path env` when it runs. Otherwise the environment variable,
    then .ai-paths at the cwd, then the default apply, and a relative directory
    is anchored at the git root.
    """
    variable, fallback = _TABLE.get(key, ("", default))
    env_map = _ai_path_env()
    if env_map:
        value = env_map.get(variable, "") or default
    else:
        value = os.environ.get(variable, "") if variable else ""
        if not value:
            value = _file_values().get(key, "") or default
    if key in _DIR_KEYS and not Path(value).is_absolute():
        value = _anchor(value)
    return value


# Temporary delegates. Every caller moves onto resolved(); then these disappear.
def specs_dir():
    return resolved("specs", ".ai/specs")


def plans_dir():
    return resolved("plans", ".ai/plans")


def plan_index_name():
    return resolved("plan_index", "00-index.md")


def seal_name():
    return resolved("seal", "SEAL.sha256")


def inbox_dir():
    return resolved("inbox", ".ai/inbox")


def sdd_dir():
    return resolved("sdd", ".ai/sdd")


def intent_dir():
    return resolved("intent", ".ai/intent")


def retros_dir():
    return resolved("retros", ".ai/retros")


def out_of_scope_dir():
    return resolved("out-of-scope", ".ai/out-of-scope")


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


def set_frontmatter_fields(path, values):
    """Rewrite named frontmatter fields in place, leaving every other byte alone.

    A field already present is replaced where it sits, keeping that line's own line
    ending. A missing one is appended inside the leading --- block. The file is read
    and written with newline="" so a CRLF file stays CRLF instead of being quietly
    converted to LF line by line. Returns True when the file changed.
    """
    with open(path, newline="") as handle:
        text = handle.read()
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        raise ValueError(f"no frontmatter block: {path}")
    end = None
    for i, line in enumerate(lines[1:], start=1):
        if line.strip() == "---":
            end = i
            break
    if end is None:
        raise ValueError(f"frontmatter block is not closed: {path}")

    # The block's own ending is what a line added to it uses.
    sample = lines[0][len(lines[0].rstrip("\r\n")):] or "\n"
    pending = dict(values)
    for i in range(1, end):
        if ":" not in lines[i]:
            continue
        name, _old = lines[i].split(":", 1)
        key = name.strip()
        if key in pending:
            ending = lines[i][len(lines[i].rstrip("\r\n")):] or sample
            lines[i] = f"{key}: {pending.pop(key)}{ending}"
    added = "".join(f"{key}: {value}{sample}" for key, value in pending.items())
    if not added and not values:
        return False
    new_text = "".join(lines[:end]) + added + "".join(lines[end:])
    if new_text == text:
        return False
    with open(path, "w", newline="") as handle:
        handle.write(new_text)
    return True


def unpublished_specs():
    """(path, status) for every spec that carries a topic and no issue number.

    `issue: none` is a deliberate standalone design: no ticket is ever wanted, so it
    is not a candidate for publishing and not drift either. `0` and an absent field
    are both "not published yet".
    """
    out = []
    for path in sorted(Path(specs_dir()).glob("*.md")):
        if not path.is_file():
            continue
        if not frontmatter_field(path, "topic"):
            continue
        issue = frontmatter_field(path, "issue")
        if issue == "none":
            continue
        if issue and issue != "0":
            continue
        out.append((str(path), frontmatter_field(path, "status") or "unknown"))
    return out


def _numbered_files(base, pattern):
    for path in sorted(base.glob(pattern)):
        if not path.is_file():
            continue
        issue = frontmatter_field(path, "issue")
        if not issue or issue == "0":
            continue
        yield issue, path


def spec_index():
    """(issue, path, status) for every spec file that names an issue."""
    out = []
    for issue, path in _numbered_files(Path(specs_dir()), "*.md"):
        out.append((issue, display_artefact(path), frontmatter_field(path, "status") or "unknown"))
    return out


def plan_index():
    """(issue, plan directory) for every plan index that names an issue."""
    base = Path(plans_dir())
    return [
        (issue, display_artefact(path.parent))
        for issue, path in _numbered_files(base, f"*/{plan_index_name()}")
    ]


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


def _git(args, stdin=None):
    """One git read in the current checkout. The CompletedProcess, never raises."""
    return subprocess.run(["git"] + [str(a) for a in args], capture_output=True, text=True, input=stdin)


def _patch_id(diff_text):
    """The stable patch-id token for a diff, or "" when the diff carries none."""
    if not diff_text.strip():
        return ""
    r = _git(["patch-id", "--stable"], stdin=diff_text)
    if r.returncode != 0:
        return ""
    token = r.stdout.split()
    return token[0] if token and token[0].strip("0") else ""


def branch_on_base(branch, base):
    """(landed, proof) for a branch against a base branch in this checkout.
    Landed: the branch head is an ancestor of the base, or one recent base commit
    carries exactly the same whole-branch patch (a squash merge). Exact match only.
    """
    ref = ""
    for candidate in (f"refs/heads/{branch}", f"refs/remotes/origin/{branch}"):
        if _git(["rev-parse", "--verify", "--quiet", candidate]).returncode == 0:
            ref = candidate
            break
    if not ref:
        return False, f"no such branch '{branch}'"
    if not base or _git(["rev-parse", "--verify", "--quiet", f"refs/heads/{base}"]).returncode != 0:
        return False, f"no such base branch '{base}'"
    if _git(["merge-base", "--is-ancestor", ref, base]).returncode == 0:
        return True, "ancestor"
    diff = _git(["diff", f"{base}...{ref}"])
    wanted = _patch_id(diff.stdout if diff.returncode == 0 else "")
    if not wanted:
        return False, "empty diff"
    log = _git(["log", "--format=%H", "-n", "50", base])
    if log.returncode != 0:
        return False, f"not on '{base}'"
    for commit in log.stdout.split():
        show = _git(["show", commit])
        if show.returncode == 0 and _patch_id(show.stdout) == wanted:
            return True, f"squashed as {commit[:12]}"
    return False, f"not on '{base}'"
