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


def main_worktree_root():
    """The main checkout of a linked worktree, or "" when there is none."""
    result = subprocess.run(
        ["git", "worktree", "list", "--porcelain"],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        return ""
    for line in result.stdout.splitlines():
        if line.startswith("worktree "):
            return line[len("worktree "):].strip()
    return ""


def specs_dirs():
    """Every directory a spec may live in, resolved. The main checkout counts."""
    configured = specs_dir()
    first = Path(configured).resolve()
    dirs = [first]
    if not Path(configured).is_absolute() and Path(configured).parts[:1] == (".ai",):
        main = main_worktree_root()
        if main:
            second = (Path(main) / configured).resolve()
            if second != first:
                dirs.append(second)
    return dirs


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


def frontmatter_list(path, key):
    """List value of `key` in a leading --- block. Empty list when absent.

    Reads the block form (`touches:` then `- item` lines) and the inline form.
    """
    try:
        lines = Path(path).read_text().splitlines()
    except OSError:
        return []
    if not lines or lines[0].strip() != "---":
        return []
    found = False
    out = []
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if line.startswith(key + ":"):
            value = line.split(":", 1)[1].strip()
            if value:
                value = value.strip("[]")
                return [i.strip().strip("\"'") for i in value.split(",") if i.strip()]
            found = True
            continue
        if not found:
            continue
        stripped = line.strip()
        if stripped.startswith("- "):
            out.append(stripped[2:].strip().strip("\"'"))
        elif stripped:
            break
    return out


def drift_over(base, touches):
    """(state, count, moved) for base..HEAD over touches in this checkout.
    "diverged" when base is unknown or not an ancestor of HEAD, "current" when
    no listed path moved, else "moved" with sorted unique paths. Local git only.
    """
    if not touches:
        return ("current", 0, [])
    if _git(["rev-parse", "--verify", "--quiet", base + "^{commit}"]).returncode != 0:
        return ("diverged", 0, [])
    if _git(["merge-base", "--is-ancestor", base, "HEAD"]).returncode != 0:
        return ("diverged", 0, [])
    span = base + "..HEAD"
    commits = _git(["log", "--format=%H", span, "--"] + list(touches)).stdout.split()
    if not commits:
        return ("current", 0, [])
    names = _git(["log", "--format=", "--name-only", span, "--"] + list(touches)).stdout.splitlines()
    moved = sorted({n.strip() for n in names if n.strip()})
    return ("moved", len(commits), moved)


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
    pattern = f"{specs_dir()}/*.md"
    for path in sorted(Path().glob(pattern)):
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
