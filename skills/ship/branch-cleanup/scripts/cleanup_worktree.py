#!/usr/bin/env python3
"""Reclaim a finished worktree without losing the state git cannot see.

`git worktree remove` refuses on a modified tracked file, so it looks safe. It
succeeds on ignored files, which is where every agent artefact lives: the ai dirs,
`.study`. It takes them with the directory and says nothing.

This command copies that ignored state into the main checkout first, refuses to
touch a worktree that holds uncommitted branch content, and only then removes it.

  cleanup_worktree.py <path>                  salvage, then remove
  cleanup_worktree.py --branch feat/x         find the worktree by branch
  cleanup_worktree.py --keep-worktree <path>  salvage only; the host removes it
  cleanup_worktree.py --dry-run <path>        report, change nothing
  cleanup_worktree.py --delete-branch <path>  also delete, only when merged

`--delete-branch` accepts three proofs that the work is on the base branch: the
branch is an ancestor of it (a merge commit, a rebase, a fast-forward), a commit
on the base carries exactly the same patch (a squash merge, which is invisible
to the ancestry test), or the branch tree equals the base tree (a rebase merge,
which rewrites every commit). It searches the last 50 commits, on the local
base and then on `origin/<base>` when that ref exists, because a merge made on
the forge reaches `origin` before the local branch. A partial squash, a squash
whose conflicts were resolved differently, or a differing tree does not match
and the branch is kept. The script never fetches, so a stale remote-tracking
ref gives the old
answer rather than a wrong delete.

The sweep set comes from the `env` call to ai-path through uvx, so a repository
that moves a directory, by file or by environment variable, is handled without
editing this file. Directories outside the main checkout are skipped, and
`.ai`/`.study` stay in the list. A run that cannot run uvx stops before the
sweep, so no state is lost silently.

Exit codes: 0 done, 1 usage, 2 no such worktree, 3 unsafe target,
4 uncommitted branch content, 5 conflict outside the ai dirs, 6 a git command failed,
7 uvx is missing or an ai-path call through uvx failed. 8 uncleared
artefacts are present, so removal is refused.
Non-zero always means the worktree is still on disk.
"""

from __future__ import annotations

import filecmp
import os
import re
import shutil
import subprocess
import sys

WORKTREE_PREFIXES = (".worktrees", "worktrees")
FALLBACK_DIRS = (".ai", ".study")
DENY_SEGMENTS = {"node_modules", ".venv", "venv", "dist", "build", "target",
                 "__pycache__", ".pytest_cache"}
BASES = ("main", "master", "develop")

# How far back to look for a squash commit whose content matches the branch.
# 50 covers a busy week on most repos; the search costs one `git show` per
# commit, measured at about 1ms each, so this is not a place to be stingy.
SQUASH_SCAN = 50

EXIT_OK = 0
EXIT_USAGE = 1
EXIT_NO_TARGET = 2
EXIT_UNSAFE = 3
EXIT_BLOCKED = 4
EXIT_CONFLICT = 5
EXIT_GIT = 6
EXIT_UVX = 7
EXIT_UNCLEARED = 8

USAGE = __doc__.split("Exit codes:")[0].strip()


def git(args, cwd, stdin=None):
    return subprocess.run(["git", *args], cwd=str(cwd), capture_output=True,
                          text=True, input=stdin)


def nul_paths(text):
    return [p for p in text.split("\0") if p]


def main_checkout(start):
    """The main checkout, resolved from the common git directory."""
    r = git(["rev-parse", "--git-common-dir"], start)
    if r.returncode != 0:
        return None
    common = r.stdout.strip()
    if not common:
        return None
    common = common if os.path.isabs(common) else os.path.join(str(start), common)
    return os.path.realpath(os.path.dirname(os.path.realpath(common)))


def worktree_table(main):
    r = git(["worktree", "list", "--porcelain"], main)
    if r.returncode != 0:
        return []
    entries, cur = [], {}
    for line in r.stdout.splitlines():
        if not line.strip():
            if cur:
                entries.append(cur)
                cur = {}
            continue
        key, _, value = line.partition(" ")
        cur[key] = value
    if cur:
        entries.append(cur)
    return entries


def resolve(entries, path_arg, branch):
    """-> (entry, error). A branch must match exactly one worktree."""
    if branch:
        ref = branch if branch.startswith("refs/heads/") else "refs/heads/" + branch
        hits = [e for e in entries if e.get("branch") == ref]
        if not hits:
            return None, f"no worktree has {branch} checked out"
        if len(hits) > 1:
            where = ", ".join(e.get("worktree", "?") for e in hits)
            return None, f"{len(hits)} worktrees have {branch} checked out: {where}"
        return hits[0], None
    want = os.path.realpath(path_arg)
    for e in entries:
        if os.path.realpath(e.get("worktree", "")) == want:
            return e, None
    return None, f"not a registered worktree: {path_arg}"


def _ai_path(main, *args):
    """stdout of one ai-path call through uvx.

    Stops the run when uvx is missing or the call fails. A silent empty
    answer would sweep only the fallback dirs and drop relocated state.
    """
    call = "uvx --from chewcw-ai-path@latest ai-path " + " ".join(args)
    if shutil.which("uvx") is None:
        print(f"error: uvx is missing; cannot run `{call}`", file=sys.stderr)
        raise SystemExit(EXIT_UVX)
    r = subprocess.run(["uvx", "--from", "chewcw-ai-path@latest", "ai-path",
                        *args], capture_output=True, text=True, cwd=str(main))
    if r.returncode != 0:
        detail = r.stderr.strip()
        print(f"error: `{call}` failed ({r.returncode})"
              + (f": {detail}" if detail else ""), file=sys.stderr)
        raise SystemExit(EXIT_UVX)
    return r.stdout


def incoming_root(main):
    """-> (incoming root, ai prefix) for conflict copies.

    The sdd answer sits two levels under the ai root. Any probe failure
    falls back to the default layout under the main checkout.
    """
    fallback = os.path.join(main, ".ai", "_incoming")
    fallback_prefix = ".ai/"
    try:
        if shutil.which("uvx") is None:
            return fallback, fallback_prefix
        r = subprocess.run(["uvx", "--from", "chewcw-ai-path@latest", "ai-path",
                            "sdd", "--name", "_incoming-probe"],
                           capture_output=True, text=True, cwd=str(main))
        if r.returncode != 0:
            return fallback, fallback_prefix
        lines = [line.strip() for line in r.stdout.splitlines() if line.strip()]
        if not lines or not os.path.isabs(lines[0]):
            return fallback, fallback_prefix
        ai_root = os.path.dirname(os.path.dirname(lines[0]))
    except Exception:
        return fallback, fallback_prefix
    rel = inside_main(main, ai_root)
    prefix = rel.replace(os.sep, "/") + "/" if rel and rel != "." else fallback_prefix
    return os.path.join(ai_root, "_incoming"), prefix


def inside_main(main, value):
    """The repo-relative form of a path inside the main checkout, or ""."""
    real = os.path.realpath(value)
    main_real = os.path.realpath(main)
    if not real.startswith(main_real + os.sep):
        return ""
    return os.path.relpath(real, main_real)


def env_dirs(main):
    """Directories `ai-path env` reports that sit inside the main checkout.

    One call, so the environment beats the settings file inside the tool and this
    file keeps no copy of the rules. A kind served by a backend with no local
    directory prints nothing, and has nothing to sweep.
    """
    dirs = []
    for line in _ai_path(main, "env").splitlines():
        _key, sep, value = line.partition("=")
        rel = inside_main(main, value) if sep and value else ""
        if rel:
            dirs.append(rel)
    return dirs


# Kinds the `env` call never reports. Their default directories sit outside the
# `.ai` fallback, so without them a sweep would drop that state with the worktree.
EXTRA_KINDS = ("plan-pack", "roadmap")


def address_dirs(main):
    """Directories for EXTRA_KINDS, from the `address` call through uvx.

    The address names the backend, so a kind served elsewhere is skipped instead
    of being written to a guessed directory.
    """
    dirs = []
    for kind in EXTRA_KINDS:
        scheme, _, target = _ai_path(main, "address", kind).strip().partition(":")
        rel = inside_main(main, target) if scheme == "fs" and target else ""
        if rel:
            dirs.append(rel)
    return dirs


def sweep_prefixes(main, worktree):
    """Relative dirs whose ignored files are agent state, not branch work."""
    dirs = set(FALLBACK_DIRS)
    dirs.update(env_dirs(main))
    dirs.update(address_dirs(main))
    keep = []
    for d in sorted(dirs):
        d = d.rstrip("/")
        if not d or os.path.isabs(d) or d == ".." or d.startswith("../"):
            continue
        if "/" not in d and not (os.path.isdir(os.path.join(main, d))
                                 or os.path.isdir(os.path.join(worktree, d))):
            continue  # a plain name with no directory in either checkout
        keep.append(d)
    return keep


def under(rel, prefixes):
    return any(rel == p or rel.startswith(p + "/") for p in prefixes)


def denied(rel):
    return any(part in DENY_SEGMENTS for part in rel.split("/"))


def listing(worktree, prefixes):
    """-> (sweep, blocked). Branch content blocks; agent state is swept."""
    untracked = nul_paths(git(["ls-files", "-z", "--others", "--exclude-standard"],
                              worktree).stdout)
    ignored = nul_paths(git(["ls-files", "-z", "--others", "--ignored",
                             "--exclude-standard"], worktree).stdout)
    sweep, blocked = [], []
    for rel in sorted(set(untracked) | set(ignored)):
        if denied(rel):
            continue
        if under(rel, prefixes):
            sweep.append(rel)
        elif rel in untracked:
            blocked.append((rel, "untracked, outside the agent directories"))
    status = git(["status", "--porcelain", "--untracked-files=no"], worktree).stdout
    for line in status.splitlines():
        if line.strip():
            blocked.append((line[3:].strip() or line.strip(),
                            "uncommitted change to a tracked file"))
    return sweep, blocked


def same(src, dst):
    if os.path.lexists(src) and os.path.lexists(dst):
        if os.path.realpath(src) == os.path.realpath(dst):
            return True
    if os.path.islink(src) or os.path.islink(dst):
        if not (os.path.islink(src) and os.path.islink(dst)):
            return False
        return os.readlink(src) == os.readlink(dst)
    if not (os.path.isfile(src) and os.path.isfile(dst)):
        return False
    if os.path.getsize(src) != os.path.getsize(dst):
        return False
    return filecmp.cmp(src, dst, shallow=False)


ARTEFACT_KINDS = (("QUEUE_SPECS_DIR", ".ai/specs"),
                  ("QUEUE_PLANS_DIR", ".ai/plans"),
                  ("AI_EVIDENCE_DIR", ".ai/evidence"))


def artefact_dirs(main):
    """-> ([(env key, repo-relative dir)], ai root) for the guarded kinds.

    One `env` call reads the three kind dirs. A kind with no env answer
    falls back to its `.ai` dir. A kind served outside the main checkout
    stays out of the guard, as the sweep already skips it.
    """
    values = {}
    for line in _ai_path(main, "env").splitlines():
        key, sep, value = line.partition("=")
        if sep:
            values[key.strip()] = value.strip()
    kinds, specs_rel = [], ".ai/specs"
    for key, fallback in ARTEFACT_KINDS:
        raw = values.get(key) or fallback
        rel = inside_main(main, raw) if os.path.isabs(raw) else raw
        rel = rel.replace(os.sep, "/").rstrip("/")
        if not rel or rel == "." or rel.startswith("../"):
            continue
        kinds.append((key, rel))
        if key == "QUEUE_SPECS_DIR":
            specs_rel = rel
    parent = os.path.dirname(specs_rel)
    ai_root = os.path.join(main, parent) if parent else os.path.join(main, ".ai")
    return kinds, ai_root


def frontmatter_fields(text):
    """The first `---` block as {key: value}. Other lines give no fields."""
    fields = {}
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return fields
    for line in lines[1:]:
        if line.strip() == "---":
            break
        key, sep, value = line.partition(":")
        if sep:
            fields[key.strip()] = value.strip()
    return fields


def issue_is_named(fields):
    return fields.get("issue", "") not in ("", "0", "none")


def read_fields(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as handle:
            return frontmatter_fields(handle.read())
    except OSError:
        return {}


def spec_published(src):
    fields = read_fields(src)
    return issue_is_named(fields) and bool(fields.get("spec_in"))


def plan_published(src):
    # A sealed plan cleared every rung gate that checks publication.
    plan_dir = os.path.dirname(src)
    if not os.path.isfile(os.path.join(plan_dir, "SEAL.sha256")):
        return False
    fields = read_fields(os.path.join(plan_dir, "00-index.md"))
    return issue_is_named(fields) and bool(fields.get("spec"))


def waived_paths(ai_root):
    waived = set()
    try:
        with open(os.path.join(ai_root, "waived-artefacts.txt"),
                  encoding="utf-8", errors="ignore") as handle:
            lines = handle.read().splitlines()
    except OSError:
        return waived
    for line in lines:
        entry = line.strip()
        if entry and not entry.startswith("#"):
            waived.add(entry)
    return waived


def uncleared_artefacts(worktree, main, sweep, kinds, waived):
    """Guarded files with no clearance route, judged before the sweep copies.

    A file identical in the main store clears. A copy this run makes does
    not, because the caller runs this check before any copy lands.
    """
    out = []
    for rel in sweep:
        kind = None
        for key, prefix in kinds:
            if rel == prefix or rel.startswith(prefix + "/"):
                kind = key
                break
        if kind is None or rel in waived:
            continue
        src = os.path.join(worktree, rel)
        dst = os.path.join(main, rel)
        if os.path.lexists(dst) and same(src, dst):
            continue
        if kind == "QUEUE_SPECS_DIR" and spec_published(src):
            continue
        if kind == "QUEUE_PLANS_DIR" and plan_published(src):
            continue
        out.append(rel)
    return out


def place(src, dst, worktree, main, dry):
    """Copy one path, keeping a symlink and retargeting one into the old tree."""
    if dry:
        return
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if os.path.islink(src):
        target = os.readlink(src)
        if os.path.isabs(target):
            real = os.path.realpath(target)
            if real == worktree or real.startswith(worktree + os.sep):
                target = os.path.join(main, os.path.relpath(real, worktree))
        if os.path.lexists(dst):
            os.unlink(dst)
        os.symlink(target, dst)
    else:
        shutil.copy2(src, dst, follow_symlinks=False)


def slug(value):
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", value or "").strip("-")
    return cleaned or "worktree"


def removable(worktree, main):
    """Only the fallback locations are ours. Every other one belongs to the host."""
    real = os.path.realpath(worktree)
    for prefix in WORKTREE_PREFIXES:
        base = os.path.realpath(os.path.join(main, prefix))
        if real.startswith(base + os.sep):
            return True
    return False


def base_branch(main, given):
    if given:
        return given
    r = git(["symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD"], main)
    if r.returncode == 0 and r.stdout.strip():
        name = r.stdout.strip()
        return name.split("/", 1)[1] if "/" in name else name
    for name in BASES:
        if git(["rev-parse", "--verify", "--quiet", "refs/heads/" + name],
               main).returncode == 0:
            return name
    return ""


def branch_patch_id(main, branch, base):
    """The patch-id of everything the branch adds to base, or "".

    Cumulative on purpose: a squash merge collapses every commit into one, so
    only the whole-branch diff can match. `--stable` keeps the id independent
    of diff ordering and whitespace context.
    """
    r = git(["diff", f"{base}...refs/heads/{branch}"], main)
    if r.returncode != 0 or not r.stdout.strip():
        return ""
    p = git(["patch-id", "--stable"], main, stdin=r.stdout)
    if p.returncode != 0:
        return ""
    token = p.stdout.split()
    return token[0] if token else ""


def squash_on_base(main, branch, base):
    """The base commit whose content equals the branch's, or "".

    Only an exact match counts. A partial squash, a branch that gained a commit
    after the merge, and a squash whose conflict was resolved differently all
    produce a different id and are correctly refused.
    """
    wanted = branch_patch_id(main, branch, base)
    if not wanted or wanted.strip("0") == "":
        return ""
    head = git(["rev-parse", "--verify", "--quiet", base], main)
    if head.returncode != 0:
        return ""
    log = git(["log", "--format=%H", "-n", str(SQUASH_SCAN), base], main)
    if log.returncode != 0:
        return ""
    for commit in log.stdout.split():
        show = git(["show", commit], main)
        if show.returncode != 0:
            continue
        p = git(["patch-id", "--stable"], main, stdin=show.stdout)
        if p.returncode != 0:
            continue
        token = p.stdout.split()
        if token and token[0] == wanted:
            return commit[:12]
    return ""


def ref_exists(main, ref):
    return git(["rev-parse", "--verify", "--quiet", ref], main).returncode == 0


def base_is_behind(main, base, remote):
    """True when the remote-tracking ref holds commits the local base lacks."""
    r = git(["rev-list", "--count", f"{base}..{remote}"], main)
    if r.returncode != 0:
        return False
    try:
        return int(r.stdout.strip()) > 0
    except ValueError:
        return False


def same_tree(main, branch, ref):
    """True when the branch tip tree equals the tree at the checked ref.

    A rebase merge rewrites every branch commit, so the ancestry and
    single-commit patch proofs both miss it. The end tree still matches
    when every branch change landed on the ref.
    """
    trees = []
    for rev in (ref, "refs/heads/" + branch):
        r = git(["rev-parse", "--verify", "--quiet", rev + "^{tree}"], main)
        if r.returncode != 0 or not r.stdout.strip():
            return False
        trees.append(r.stdout.strip())
    return trees[0] == trees[1]


def delete_branch(main, branch, base, dry_run):
    """Safe delete only. Never forced.

    Three ways a branch is provably on base: it is an ancestor of it, a commit
    on base carries exactly the same patch, or its tree equals the base tree.
    The second catches a squash merge, which the ancestry test cannot see. The
    third catches a rebase merge, which rewrites every commit. Anything else
    is kept.
    """
    if not branch:
        return "kept", "detached HEAD"
    if git(["rev-parse", "--verify", "--quiet", "refs/heads/" + branch],
           main).returncode != 0:
        return "absent", "already gone"
    if not base:
        return "kept", "no base branch to compare against"
    if git(["merge-base", "--is-ancestor", "refs/heads/" + branch, base],
           main).returncode == 0:
        if dry_run:
            return "deleted", branch
        r = git(["branch", "-d", branch], main)
        if r.returncode != 0:
            return "failed", r.stderr.strip()
        return "deleted", branch
    # A merge made on the forge lands on origin/base first, so the local base can
    # still be a merge behind. Searching both refs stops the "kept" line from
    # sending the operator to `git branch -D`, which this safe delete exists to
    # prevent.
    remote = "origin/" + base
    for ref in (base, remote):
        if ref == remote and not ref_exists(main, ref):
            continue
        commit = squash_on_base(main, branch, ref)
        if commit:
            if dry_run:
                return "deleted", f"squashed as {commit} on {ref}"
            r = git(["branch", "-D", branch], main)
            if r.returncode != 0:
                return "failed", r.stderr.strip()
            return "deleted", f"squashed as {commit} on {ref}"
    if same_tree(main, branch, base):
        if dry_run:
            return "deleted", f"same tree as {base}"
        r = git(["branch", "-D", branch], main)
        if r.returncode != 0:
            return "failed", r.stderr.strip()
        return "deleted", f"same tree as {base}"
    if ref_exists(main, remote) and base_is_behind(main, base, remote):
        return "kept", f"local {base} is behind {remote}; pull and re-run"
    return "kept", f"content not on {base}"


def parse(argv):
    opts = {"dry_run": False, "keep": False, "delete_branch": False,
            "base": "", "branch": "", "path": ""}
    i = 0
    while i < len(argv):
        arg = argv[i]
        if arg in ("-h", "--help"):
            print(USAGE)
            raise SystemExit(EXIT_OK)
        if arg == "--dry-run":
            opts["dry_run"] = True
        elif arg == "--keep-worktree":
            opts["keep"] = True
        elif arg == "--delete-branch":
            opts["delete_branch"] = True
        elif arg in ("--base", "--branch"):
            if i + 1 >= len(argv):
                raise ValueError(f"{arg} needs a value")
            opts[arg[2:]] = argv[i + 1]
            i += 1
        elif arg.startswith("-"):
            raise ValueError(f"unknown option: {arg}")
        else:
            if opts["path"]:
                raise ValueError("give one worktree path, not two")
            opts["path"] = arg
        i += 1
    if bool(opts["path"]) == bool(opts["branch"]):
        raise ValueError("give a worktree path, or --branch NAME")
    return opts


def main(argv):
    try:
        opts = parse(argv)
    except ValueError as exc:
        print(f"error: {exc}\n\n{USAGE}", file=sys.stderr)
        return EXIT_USAGE

    main_root = main_checkout(os.getcwd())
    if main_root is None:
        print("error: not inside a git checkout", file=sys.stderr)
        return EXIT_NO_TARGET

    entries = worktree_table(main_root)
    if not entries:
        print("error: git worktree list returned nothing", file=sys.stderr)
        return EXIT_GIT

    entry, error = resolve(entries, opts["path"], opts["branch"])
    if error:
        known = ", ".join(e.get("worktree", "?") for e in entries)
        print(f"error: {error}\nknown worktrees: {known}", file=sys.stderr)
        return EXIT_NO_TARGET

    worktree = os.path.realpath(entry.get("worktree", ""))
    if worktree == main_root:
        print("error: that is the main checkout, there is nothing to clean",
              file=sys.stderr)
        return EXIT_UNSAFE
    if not os.path.isdir(worktree):
        print(f"error: worktree directory is gone: {worktree}\n"
              f"run `git worktree prune` in {main_root}", file=sys.stderr)
        return EXIT_NO_TARGET

    branch_ref = entry.get("branch", "")
    branch = branch_ref[len("refs/heads/"):] if branch_ref.startswith("refs/heads/") else ""
    label = branch or "detached HEAD"

    incoming, ai_prefix = incoming_root(main_root)
    prefixes = sweep_prefixes(main_root, worktree)
    sweep, blocked = listing(worktree, prefixes)
    kinds, ai_root = artefact_dirs(main_root)
    uncleared = uncleared_artefacts(worktree, main_root, sweep, kinds,
                                    waived_paths(ai_root))

    conflict_root = os.path.join(incoming,
                                 slug(branch or entry.get("HEAD", "detached")))
    copied, identical, conflicts, refused = [], [], [], []
    shared_links = []
    for rel in sweep:
        src = os.path.join(worktree, rel)
        dst = os.path.join(main_root, rel)
        if not os.path.lexists(dst):
            place(src, dst, worktree, main_root, opts["dry_run"])
            copied.append(rel)
        elif same(src, dst):
            identical.append(rel)
            if os.path.islink(src):
                shared_links.append(src)
        elif rel.startswith(ai_prefix):
            alt = os.path.join(conflict_root, rel)
            if os.path.lexists(alt) and not same(src, alt):
                refused.append(f"{rel} (conflict copy already exists at "
                               f"{os.path.relpath(alt, main_root)})")
                continue
            if not os.path.lexists(alt):
                place(src, alt, worktree, main_root, opts["dry_run"])
            conflicts.append(rel)
        else:
            refused.append(f"{rel} (main checkout has a different version)")

    print(f"worktree  {worktree}  ({label})")
    print(f"main      {main_root}")
    print(f"copied    {len(copied)}")
    print(f"identical {len(identical)}")
    print(f"conflict  {len(conflicts)}"
          + (f"  -> {os.path.relpath(conflict_root, main_root)}" if conflicts else ""))
    print(f"blocked   {len(blocked) + len(refused)}")
    print(f"uncleared {len(uncleared)}")
    for rel in copied:
        print(f"  copied   {rel}")
    for rel in conflicts:
        print(f"  conflict {rel} -> "
              f"{os.path.relpath(os.path.join(conflict_root, rel), main_root)}")
    for rel, why in blocked:
        print(f"  blocked  {rel}: {why}")
    for line in refused:
        print(f"  blocked  {line}")
    for rel in uncleared:
        print(f"  uncleared {rel}")

    can_remove = not blocked and not refused and not uncleared and not opts["keep"] \
        and removable(worktree, main_root)

    if blocked:
        print("removed   no (uncommitted branch content)")
        verdict = EXIT_BLOCKED
    elif refused:
        print("removed   no (conflict needs a human)")
        verdict = EXIT_CONFLICT
    elif opts["keep"]:
        print("removed   no (--keep-worktree; the host owns this workspace)")
        verdict = EXIT_OK
    elif not removable(worktree, main_root):
        print("removed   no (outside .worktrees/ and worktrees/; the host owns it)")
        verdict = EXIT_OK
    elif opts["dry_run"] and uncleared:
        print("removed   would refuse (uncleared artefacts)")
        verdict = EXIT_UNCLEARED
    elif opts["dry_run"]:
        print("removed   would remove")
        verdict = EXIT_OK
    elif uncleared:
        print("removed   no (uncleared artefacts)")
        verdict = EXIT_UNCLEARED
    else:
        for link in shared_links:
            if os.path.islink(link):
                os.unlink(link)
        r = git(["worktree", "remove", worktree], main_root)
        if r.returncode != 0:
            print(f"removed   no (git refused: {r.stderr.strip()})")
            verdict = EXIT_GIT
        else:
            git(["worktree", "prune"], main_root)
            print("removed   yes")
            verdict = EXIT_OK

    if opts["delete_branch"]:
        base = "" if (blocked or refused or uncleared) else base_branch(main_root, opts["base"])
        state, detail = delete_branch(main_root, branch, base, opts["dry_run"])
        prefix = "would be " if opts["dry_run"] and state != "absent" else ""
        print(f"branch    {prefix}{state} ({detail})")
        if state == "failed" and verdict == EXIT_OK:
            verdict = EXIT_GIT
    elif can_remove and not opts["dry_run"]:
        print("branch    kept (say --delete-branch to remove it)")

    return verdict


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
