#!/usr/bin/env python3
"""Behaviour tests for cleanup_worktree.py, run against throwaway repositories.

  python3 scripts/test_cleanup_worktree.py

Prints one line per check and exits 1 if any check failed. Standard library only,
no network, no dependency on the working tree's own git state.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=str(repo), capture_output=True,
                          text=True, check=True)


STUB_BIN = [None]


def write_uvx_stub(bindir: Path):
    """A stand-in `uvx` that answers the ai-path calls the script makes.

    It reads `.ai-paths` in the directory it runs from (the main checkout),
    honours `AI_<KIND>_DIR` overrides, and reports the default plan-pack
    directory. Success cases put it first on PATH.
    """
    bindir.mkdir(parents=True, exist_ok=True)
    stub = bindir / "uvx"
    stub.write_text('''#!/usr/bin/env python3
import os, sys
args = sys.argv[1:]
if args[:1] == ["--from"]:
    args = args[2:]
if not args or args[0] != "ai-path" or len(args) < 2:
    print("stub uvx: unexpected call " + " ".join(sys.argv[1:]), file=sys.stderr)
    raise SystemExit(2)
cmd = args[1:]
cwd = os.getcwd()
config = {}
cfg = os.path.join(cwd, ".ai-paths")
if os.path.exists(cfg):
    for line in open(cfg):
        key, sep, value = line.partition("=")
        if sep and key.strip():
            config[key.strip()] = value.strip()
def resolve(kind, default_rel):
    rel = os.environ.get("AI_" + kind.upper() + "_DIR") or config.get(kind) or default_rel
    return rel if os.path.isabs(rel) else os.path.join(cwd, rel)
if cmd[0] == "env":
    for kind, rel in config.items():
        print(f"{kind}={resolve(kind, rel)}")
elif cmd[0] == "address" and len(cmd) == 2:
    default = "docs/plan/pack" if cmd[1] == "plan-pack" else ".ai/roadmap"
    print(f"fs:{resolve(cmd[1], default)}")
else:
    print("stub uvx: unsupported ai-path call " + " ".join(cmd), file=sys.stderr)
    raise SystemExit(2)
''')
    stub.chmod(0o755)


def run(*args, cwd=None, env=None):
    effective = dict(os.environ if env is None else env)
    if STUB_BIN[0] is not None and not effective.get("CW_SKIP_UVX_STUB"):
        effective["PATH"] = f"{STUB_BIN[0]}:{effective.get('PATH', '')}"
    return subprocess.run([sys.executable, str(HERE / "cleanup_worktree.py"), *args],
                          cwd=str(cwd), capture_output=True, text=True, env=effective)


def make_repo(root: Path) -> Path:
    repo = root / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / ".gitignore").write_text(
        ".ai/\n.study/\n.worktrees/\nnode_modules/\n")
    (repo / "src" / "a.js").write_text("export const a = 1;\n")
    git(repo, "init", "-q", "-b", "main")
    git(repo, "add", ".")
    git(repo, "-c", "user.name=t", "-c", "user.email=t@e", "commit", "-qm", "init")
    return repo


def add_worktree(repo: Path, branch: str = "feat/a") -> Path:
    path = repo / ".worktrees" / branch
    git(repo, "worktree", "add", "-q", str(path), "-b", branch)
    return path


def commit_on(repo: Path, message: str):
    git(repo, "-c", "user.name=t", "-c", "user.email=t@e", "commit", "-qam", message)


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write_sealed_plan(base: Path, name: str, body: str) -> str:
    index = "---\nissue: 366\nspec: branch-cleanup-artefact-guard@2\n---\n" + body
    write(base / ".ai" / "plans" / name / "00-index.md", index)
    write(base / ".ai" / "plans" / name / "SEAL.sha256", "seal\n")
    return index


failures = []
checks = [0]


def check(name: str, ok: bool, detail: str = ""):
    checks[0] += 1
    if ok:
        print(f"  ok   {name}")
    else:
        print(f"  FAIL {name}")
        if detail:
            for line in detail.splitlines()[:8]:
                print(f"       {line}")
        failures.append(name)


def repo_case(fn):
    """Run one case in a fresh temporary directory holding a fresh repository."""
    def wrapper():
        print(fn.__name__.replace("_", " "))
        with tempfile.TemporaryDirectory(prefix="cw-") as tmp:
            root = Path(tmp)
            stub_bin = root / "stubbin"
            write_uvx_stub(stub_bin)
            STUB_BIN[0] = str(stub_bin)
            try:
                fn(root, make_repo(root))
            finally:
                STUB_BIN[0] = None
    wrapper.__name__ = fn.__name__
    return wrapper


@repo_case
def copies_ignored_state_and_removes_the_worktree(root, repo):
    wt = add_worktree(repo)
    text = write_sealed_plan(wt, "x", "plan\n")
    result = run(str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("plan copied to the main checkout",
          (repo / ".ai" / "plans" / "x" / "00-index.md").read_text() == text)
    check("worktree removed", not wt.exists())
    check("reported two copies", "copied    2" in result.stdout, result.stdout)


@repo_case
def study_is_swept_because_it_is_never_shared(root, repo):
    wt = add_worktree(repo)
    write(wt / ".study" / "answers" / "a.html", "<p>a</p>\n")
    result = run(str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("study file copied", (repo / ".study" / "answers" / "a.html").exists())
    check("worktree removed", not wt.exists())


@repo_case
def an_identical_file_is_counted_and_skipped(root, repo):
    wt = add_worktree(repo)
    write(repo / ".ai" / "plans" / "x" / "00-index.md", "plan\n")
    write(wt / ".ai" / "plans" / "x" / "00-index.md", "plan\n")
    before = (repo / ".ai" / "plans" / "x" / "00-index.md").stat().st_mtime
    result = run(str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("reported as identical", "identical 1" in result.stdout, result.stdout)
    check("main copy untouched",
          (repo / ".ai" / "plans" / "x" / "00-index.md").stat().st_mtime == before)


@repo_case
def a_differing_file_lands_in_the_conflict_directory(root, repo):
    wt = add_worktree(repo)
    write(repo / ".ai" / "plans" / "x" / "00-index.md", "old\n")
    text = write_sealed_plan(wt, "x", "new\n")
    result = run(str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("main copy still says old",
          (repo / ".ai" / "plans" / "x" / "00-index.md").read_text() == "old\n")
    incoming = repo / ".ai" / "_incoming" / "feat-a" / ".ai" / "plans" / "x" / "00-index.md"
    check("branch copy filed under _incoming",
          incoming.exists() and incoming.read_text() == text, str(incoming))
    check("conflict reported", "conflict .ai/plans/x/00-index.md" in result.stdout,
          result.stdout)


@repo_case
def a_conflict_outside_ai_blocks_the_removal(root, repo):
    wt = add_worktree(repo)
    write(repo / ".study" / "answers" / "a.html", "old\n")
    write(wt / ".study" / "answers" / "a.html", "new\n")
    result = run(str(wt), cwd=repo)
    check("exit 5", result.returncode == 5, result.stdout + result.stderr)
    check("worktree kept", wt.exists())
    check("main copy untouched",
          (repo / ".study" / "answers" / "a.html").read_text() == "old\n")


@repo_case
def a_tracked_modification_blocks_the_removal(root, repo):
    wt = add_worktree(repo)
    (wt / "src" / "a.js").write_text("export const a = 2;\n")
    write(wt / ".ai" / "plans" / "x" / "00-index.md", "plan\n")
    result = run(str(wt), cwd=repo)
    check("exit 4", result.returncode == 4, result.stdout + result.stderr)
    check("worktree kept", wt.exists())
    check("agent state still copied",
          (repo / ".ai" / "plans" / "x" / "00-index.md").exists())
    check("blocked file named", "src/a.js" in result.stdout, result.stdout)
    check("uncleared plan named beside the block",
          "uncleared .ai/plans/x/00-index.md" in result.stdout, result.stdout)


@repo_case
def untracked_branch_content_blocks_the_removal(root, repo):
    wt = add_worktree(repo)
    write(wt / "src" / "new.js", "export const b = 2;\n")
    result = run(str(wt), cwd=repo)
    check("exit 4", result.returncode == 4, result.stdout + result.stderr)
    check("worktree kept", wt.exists())
    check("not copied to the main checkout", not (repo / "src" / "new.js").exists())


@repo_case
def the_branch_form_resolves_the_worktree(root, repo):
    wt = add_worktree(repo, "feat/x")
    write_sealed_plan(wt, "y", "p\n")
    result = run("--branch", "feat/x", cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("removed the worktree the branch names", not wt.exists())


@repo_case
def an_unknown_branch_is_an_error(root, repo):
    add_worktree(repo)
    result = run("--branch", "nope", cwd=repo)
    check("exit 2", result.returncode == 2, result.stdout + result.stderr)


@repo_case
def a_dry_run_writes_nothing(root, repo):
    wt = add_worktree(repo)
    write_sealed_plan(wt, "x", "plan\n")
    result = run("--dry-run", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("worktree kept", wt.exists())
    check("nothing copied", not (repo / ".ai" / "plans").exists())
    check("would remove reported", "would remove" in result.stdout, result.stdout)


@repo_case
def the_keep_flag_preserves_the_directory(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "plans" / "x" / "00-index.md", "plan\n")
    result = run("--keep-worktree", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("worktree kept", wt.exists())
    check("state copied", (repo / ".ai" / "plans" / "x" / "00-index.md").exists())


@repo_case
def a_second_run_copies_nothing(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "plans" / "x" / "00-index.md", "plan\n")
    run("--keep-worktree", str(wt), cwd=repo)
    again = run("--keep-worktree", str(wt), cwd=repo)
    check("exit 0", again.returncode == 0, again.stdout + again.stderr)
    check("nothing copied the second time",
          "copied    0" in again.stdout and "identical 1" in again.stdout,
          again.stdout)


@repo_case
def a_unique_spec_refuses_removal(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "specs" / "2026-01-01-x-design.md", "draft\n")
    result = run(str(wt), cwd=repo)
    check("exit 8", result.returncode == 8, result.stdout + result.stderr)
    check("worktree kept", wt.exists())
    check("uncleared count reported", "uncleared 1" in result.stdout, result.stdout)
    check("uncleared path named",
          "uncleared .ai/specs/2026-01-01-x-design.md" in result.stdout, result.stdout)
    check("removal refused", "removed   no (uncleared artefacts)" in result.stdout,
          result.stdout)
    check("spec still salvaged to the main checkout",
          (repo / ".ai" / "specs" / "2026-01-01-x-design.md").read_text() == "draft\n")


@repo_case
def the_run_after_a_refusal_clears_as_identical(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "specs" / "2026-01-01-x-design.md", "draft\n")
    first = run(str(wt), cwd=repo)
    check("first run exits 8", first.returncode == 8, first.stdout + first.stderr)
    again = run(str(wt), cwd=repo)
    check("second run exits 0", again.returncode == 0, again.stdout + again.stderr)
    check("worktree removed on the second run", not wt.exists())


@repo_case
def a_published_spec_clears_the_guard(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "specs" / "2026-01-01-x-design.md",
          "---\ntopic: x\nissue: 366\nspec_in: comment\n---\nbody\n")
    result = run(str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("worktree removed", not wt.exists())


@repo_case
def a_spec_without_spec_in_refuses(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "specs" / "2026-01-01-x-design.md",
          "---\ntopic: x\nissue: 366\n---\nbody\n")
    result = run(str(wt), cwd=repo)
    check("exit 8", result.returncode == 8, result.stdout + result.stderr)
    check("worktree kept", wt.exists())


@repo_case
def a_unique_evidence_file_refuses(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "evidence" / "run.txt", "evidence\n")
    result = run(str(wt), cwd=repo)
    check("exit 8", result.returncode == 8, result.stdout + result.stderr)
    check("worktree kept", wt.exists())


@repo_case
def a_sealed_plan_clears_the_guard(root, repo):
    wt = add_worktree(repo)
    write_sealed_plan(wt, "x", "plan\n")
    result = run(str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("worktree removed", not wt.exists())


@repo_case
def a_plan_without_a_seal_refuses(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "plans" / "x" / "00-index.md",
          "---\nissue: 366\nspec: branch-cleanup-artefact-guard@2\n---\nplan\n")
    result = run(str(wt), cwd=repo)
    check("exit 8", result.returncode == 8, result.stdout + result.stderr)
    check("worktree kept", wt.exists())


@repo_case
def a_waived_manifest_listing_clears(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "evidence" / "run.txt", "evidence\n")
    write(repo / ".ai" / "waived-artefacts.txt",
          "# waived by a human\n\n.ai/evidence/run.txt\n")
    result = run(str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("worktree removed", not wt.exists())


@repo_case
def a_commented_manifest_line_does_not_clear(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "evidence" / "run.txt", "evidence\n")
    write(repo / ".ai" / "waived-artefacts.txt", "# .ai/evidence/run.txt\n")
    result = run(str(wt), cwd=repo)
    check("exit 8", result.returncode == 8, result.stdout + result.stderr)
    check("worktree kept", wt.exists())


@repo_case
def a_dry_run_refuses_on_uncleared_artefacts(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "specs" / "2026-01-01-x-design.md", "draft\n")
    result = run("--dry-run", str(wt), cwd=repo)
    check("exit 8", result.returncode == 8, result.stdout + result.stderr)
    check("worktree kept", wt.exists())
    check("nothing copied", not (repo / ".ai" / "specs").exists())
    check("would refuse reported",
          "removed   would refuse (uncleared artefacts)" in result.stdout, result.stdout)


@repo_case
def keep_worktree_reports_uncleared_and_exits_zero(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "specs" / "2026-01-01-x-design.md", "draft\n")
    result = run("--keep-worktree", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("worktree kept", wt.exists())
    check("uncleared path named",
          "uncleared .ai/specs/2026-01-01-x-design.md" in result.stdout, result.stdout)
    check("state copied",
          (repo / ".ai" / "specs" / "2026-01-01-x-design.md").exists())


@repo_case
def without_uvx_the_run_fails_naming_uvx(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "sdd" / "p" / "ledger.md", "task 1 complete\n")
    bindir = root / "bin"
    bindir.mkdir()
    os.symlink(shutil.which("git"), bindir / "git")
    env = dict(os.environ, PATH=str(bindir), CW_SKIP_UVX_STUB="1")
    result = run(str(wt), cwd=repo, env=env)
    check("exit nonzero", result.returncode == 7, result.stdout + result.stderr)
    check("failure names uvx", "uvx" in result.stderr, result.stderr)
    check("worktree kept", wt.exists())
    check("nothing copied",
          not (repo / ".ai" / "sdd" / "p" / "ledger.md").exists())


@repo_case
def a_failing_uvx_run_fails_naming_uvx(root, repo):
    wt = add_worktree(repo)
    write(wt / ".ai" / "sdd" / "p" / "ledger.md", "task 1 complete\n")
    bindir = root / "bin"
    bindir.mkdir()
    os.symlink(shutil.which("git"), bindir / "git")
    failing = bindir / "uvx"
    failing.write_text("#!/bin/sh\necho boom >&2\nexit 3\n")
    failing.chmod(0o755)
    env = dict(os.environ, PATH=str(bindir), CW_SKIP_UVX_STUB="1")
    result = run(str(wt), cwd=repo, env=env)
    check("exit nonzero", result.returncode == 7, result.stdout + result.stderr)
    check("failure names uvx", "uvx" in result.stderr, result.stderr)
    check("run failure is shown", "boom" in result.stderr, result.stderr)
    check("worktree kept", wt.exists())


def ignore_agent_dirs(repo):
    """Ignore the dirs the sweep cases write into, so git does not refuse."""
    path = repo / ".gitignore"
    path.write_text(path.read_text() + "journals/\ndocs/\n")
    git(repo, "add", ".gitignore")
    commit_on(repo, "ignore journals")


@repo_case
def a_relocated_kind_is_swept(root, repo):
    ignore_agent_dirs(repo)
    write(repo / ".ai-paths", "retros = journals/retros\n")
    wt = add_worktree(repo)
    write(wt / "journals" / "retros" / "r.md", "retro\n")
    result = run(str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("relocated retro copied",
          (repo / "journals" / "retros" / "r.md").exists(), result.stdout)
    check("worktree removed", not wt.exists())


@repo_case
def an_environment_override_decides_the_sweep(root, repo):
    ignore_agent_dirs(repo)
    write(repo / ".ai-paths", "retros = journals/from-file\n")
    wt = add_worktree(repo)
    write(wt / "journals" / "from-file" / "r.md", "from the file\n")
    write(wt / "journals" / "from-env" / "r.md", "from the environment\n")
    env = dict(os.environ, AI_RETROS_DIR="journals/from-env")
    result = run(str(wt), cwd=repo, env=env)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("the environment value is swept",
          (repo / "journals" / "from-env" / "r.md").exists(), result.stdout)
    check("the beaten file value is not swept",
          not (repo / "journals" / "from-file" / "r.md").exists(),
          result.stdout)


@repo_case
def a_plan_pack_is_swept_from_its_default_directory(root, repo):
    ignore_agent_dirs(repo)
    wt = add_worktree(repo)
    write(wt / "docs" / "plan" / "pack" / "00-index.md", "plan\n")
    result = run(str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("plan pack copied",
          (repo / "docs" / "plan" / "pack" / "00-index.md").exists(),
          result.stdout)


@repo_case
def the_main_checkout_is_refused(root, repo):
    result = run(str(repo), cwd=repo)
    check("exit 3", result.returncode == 3, result.stdout + result.stderr)
    check("main checkout still there", repo.exists())


@repo_case
def a_merged_branch_is_deleted(root, repo):
    wt = add_worktree(repo, "feat/m")
    write(wt / "src" / "b.js", "export const b = 2;\n")
    git(wt, "add", ".")
    commit_on(wt, "b")
    git(repo, "merge", "-q", "--ff-only", "feat/m")
    result = run("--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("branch deleted", "branch    deleted" in result.stdout, result.stdout)
    branches = git(repo, "branch", "--format=%(refname:short)").stdout.split()
    check("branch is gone from the list", "feat/m" not in branches, str(branches))


@repo_case
def a_squash_on_the_remote_with_a_stale_local_base_is_deleted(root, repo):
    """The merge reached origin first, so the local base is a merge behind."""
    wt = add_worktree(repo, "feat/remote")
    write(wt / "src" / "r.js", "export const r = 1;\n")
    git(wt, "add", ".")
    commit_on(wt, "r")
    git(repo, "merge", "--squash", "-q", "feat/remote")
    commit_on(repo, "squashed feat/remote")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(repo, "reset", "--hard", "-q", "HEAD~1")
    result = run("--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("branch deleted", "branch    deleted (squashed as" in result.stdout,
          result.stdout)
    check("names the remote ref", "on origin/main" in result.stdout, result.stdout)


@repo_case
def a_branch_merged_nowhere_with_a_stale_base_is_told_to_pull(root, repo):
    """Nothing matches and the base is behind, so say that instead of refusing."""
    wt = add_worktree(repo, "feat/behind")
    write(wt / "src" / "b.js", "export const b = 1;\n")
    git(wt, "add", ".")
    commit_on(wt, "b")
    write(repo / "src" / "other.js", "export const o = 2;\n")
    git(repo, "add", ".")
    commit_on(repo, "work that reached the remote only")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(repo, "reset", "--hard", "-q", "HEAD~1")
    result = run("--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("kept with the pull instruction",
          "branch    kept (local main is behind origin/main; pull and re-run)"
          in result.stdout, result.stdout)


@repo_case
def an_unmerged_branch_is_kept(root, repo):
    wt = add_worktree(repo, "feat/u")
    write(wt / "src" / "u.js", "export const u = 3;\n")
    git(wt, "add", ".")
    commit_on(wt, "u")
    result = run("--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("branch kept with the reason",
          "branch    kept (content not on main)" in result.stdout, result.stdout)


@repo_case
def a_squash_merged_branch_is_deleted(root, repo):
    """The ancestry test cannot see a squash merge. The patch-id can."""
    wt = add_worktree(repo, "feat/s")
    write(wt / "src" / "s1.js", "export const s1 = 1;\n")
    git(wt, "add", ".")
    commit_on(wt, "s1")
    write(wt / "src" / "s2.js", "export const s2 = 2;\n")
    git(wt, "add", ".")
    commit_on(wt, "s2")
    git(repo, "merge", "--squash", "-q", "feat/s")
    commit_on(repo, "squashed feat/s")
    # Guard the property the check depends on: ancestry alone must fail here.
    ancestry = subprocess.run(
        ["git", "merge-base", "--is-ancestor", "feat/s", "main"],
        cwd=str(repo), capture_output=True).returncode
    check("ancestry alone refuses", ancestry != 0, "ancestry unexpectedly passed")
    result = run("--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("branch deleted", "branch    deleted (squashed as" in result.stdout,
          result.stdout)
    branches = git(repo, "branch", "--format=%(refname:short)").stdout.split()
    check("branch is gone from the list", "feat/s" not in branches, str(branches))


@repo_case
def a_rebased_two_commit_merge_is_deleted(root, repo):
    """A forge rebase merge rewrites both commits onto the base."""
    wt = add_worktree(repo, "feat/rebased")
    write(wt / "src" / "rb1.js", "export const rb1 = 1;\n")
    git(wt, "add", ".")
    commit_on(wt, "rb1")
    write(wt / "src" / "rb2.js", "export const rb2 = 2;\n")
    git(wt, "add", ".")
    commit_on(wt, "rb2")
    # The same two changes land on the base as two new commits.
    write(repo / "src" / "rb1.js", "export const rb1 = 1;\n")
    git(repo, "add", ".")
    commit_on(repo, "rb1 rebased")
    write(repo / "src" / "rb2.js", "export const rb2 = 2;\n")
    git(repo, "add", ".")
    commit_on(repo, "rb2 rebased")
    ancestry = subprocess.run(
        ["git", "merge-base", "--is-ancestor", "feat/rebased", "main"],
        cwd=str(repo), capture_output=True).returncode
    check("ancestry alone refuses", ancestry != 0, "ancestry unexpectedly passed")
    result = run("--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("branch deleted, same tree",
          "branch    deleted (same tree as main)" in result.stdout, result.stdout)
    branches = git(repo, "branch", "--format=%(refname:short)").stdout.split()
    check("branch is gone from the list", "feat/rebased" not in branches, str(branches))


@repo_case
def only_the_first_rebased_commit_landed_is_kept(root, repo):
    """Only one of the two rebased commits reached the base. That is not merged."""
    wt = add_worktree(repo, "feat/partial")
    write(wt / "src" / "p1.js", "export const p1 = 1;\n")
    git(wt, "add", ".")
    commit_on(wt, "p1")
    write(wt / "src" / "p2.js", "export const p2 = 2;\n")
    git(wt, "add", ".")
    commit_on(wt, "p2")
    write(repo / "src" / "p1.js", "export const p1 = 1;\n")
    git(repo, "add", ".")
    commit_on(repo, "p1 rebased")
    result = run("--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("branch kept, content differs",
          "branch    kept (content not on main)" in result.stdout, result.stdout)
    branches = git(repo, "branch", "--format=%(refname:short)").stdout.split()
    check("branch still exists", "feat/partial" in branches, str(branches))


@repo_case
def a_squash_onto_a_moved_base_is_deleted(root, repo):
    """A squash of a stale branch still matches, because the diff is rebased in."""
    wt = add_worktree(repo, "feat/moved")
    write(wt / "src" / "m.js", "export const m = 1;\n")
    git(wt, "add", ".")
    commit_on(wt, "m")
    write(repo / "src" / "unrelated.js", "export const x = 9;\n")
    git(repo, "add", ".")
    commit_on(repo, "unrelated work on main")
    git(repo, "merge", "--squash", "-q", "feat/moved")
    commit_on(repo, "squashed feat/moved")
    result = run("--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("branch deleted", "branch    deleted (squashed as" in result.stdout,
          result.stdout)


@repo_case
def a_partial_squash_is_kept(root, repo):
    """Only one of the branch's two commits reached main. That is not merged."""
    wt = add_worktree(repo, "feat/p")
    write(wt / "src" / "p1.js", "export const p1 = 1;\n")
    git(wt, "add", ".")
    commit_on(wt, "p1")
    write(wt / "src" / "p2.js", "export const p2 = 2;\n")
    git(wt, "add", ".")
    commit_on(wt, "p2")
    # Apply only the first commit's diff onto main.
    patch = git(wt, "show", "feat/p~1", "--format=", "--patch").stdout
    subprocess.run(["git", "apply"], cwd=str(repo), input=patch,
                   text=True, check=True)
    git(repo, "add", ".")
    commit_on(repo, "only p1")
    result = run("--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("branch kept, content differs",
          "branch    kept (content not on main)" in result.stdout, result.stdout)
    branches = git(repo, "branch", "--format=%(refname:short)").stdout.split()
    check("branch still exists", "feat/p" in branches, str(branches))


@repo_case
def a_branch_that_gained_a_commit_after_the_squash_is_kept(root, repo):
    """Squashed, then more work landed on the branch. The branch is ahead."""
    wt = add_worktree(repo, "feat/g")
    write(wt / "src" / "g1.js", "export const g1 = 1;\n")
    git(wt, "add", ".")
    commit_on(wt, "g1")
    git(repo, "merge", "--squash", "-q", "feat/g")
    commit_on(repo, "squashed feat/g")
    write(wt / "src" / "g2.js", "export const g2 = 2;\n")
    git(wt, "add", ".")
    commit_on(wt, "g2 after the squash")
    result = run("--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("branch kept, content differs",
          "branch    kept (content not on main)" in result.stdout, result.stdout)
    branches = git(repo, "branch", "--format=%(refname:short)").stdout.split()
    check("branch still exists", "feat/g" in branches, str(branches))


@repo_case
def an_empty_branch_does_not_crash_the_patch_id_lookup(root, repo):
    """A branch with no commits is its own ancestor; the empty patch-id must
    not be mistaken for a squash match and must not raise."""
    wt = add_worktree(repo, "feat/empty")
    result = run("--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("branch handled without a traceback",
          "Traceback" not in (result.stdout + result.stderr),
          result.stdout + result.stderr)
    branches = git(repo, "branch", "--format=%(refname:short)").stdout.split()
    check("branch is gone or kept, not failed",
          all("failed" not in line for line in result.stdout.splitlines()),
          result.stdout)


@repo_case
def a_link_to_the_main_agent_dir_counts_as_identical(root, repo):
    write(repo / ".ai" / "plans" / "x" / "00-index.md", "plan\n")
    wt = add_worktree(repo)
    os.symlink(repo / ".ai", wt / ".ai")
    result = run(str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("linked agent dir counted identical",
          "identical 1" in result.stdout, result.stdout)
    check("plan file unchanged",
          (repo / ".ai" / "plans" / "x" / "00-index.md").read_text() == "plan\n")
    check("worktree removed", not wt.exists())


@repo_case
def a_link_to_another_dir_is_refused(root, repo):
    write(repo / ".ai" / "plans" / "x" / "00-index.md", "main\n")
    foreign = root / "foreign"
    write(foreign / "plans" / "y" / "00-index.md", "foreign\n")
    wt = add_worktree(repo)
    os.symlink(foreign, wt / ".ai")
    result = run(str(wt), cwd=repo)
    check("exit 5", result.returncode == 5, result.stdout + result.stderr)
    check("worktree kept", wt.exists())
    check("main copy untouched",
          (repo / ".ai" / "plans" / "x" / "00-index.md").read_text() == "main\n")
    check("blocked link named", "blocked  .ai" in result.stdout, result.stdout)


@repo_case
def a_dry_run_on_a_merged_branch_would_be_deleted(root, repo):
    wt = add_worktree(repo, "feat/dry-m")
    write(wt / "src" / "b.js", "export const b = 2;\n")
    git(wt, "add", ".")
    commit_on(wt, "b")
    git(repo, "merge", "-q", "--ff-only", "feat/dry-m")
    write_sealed_plan(wt, "x", "plan\n")
    result = run("--dry-run", "--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("would be deleted",
          "branch    would be deleted (feat/dry-m)" in result.stdout, result.stdout)
    branches = git(repo, "branch", "--format=%(refname:short)").stdout.split()
    check("branch still exists", "feat/dry-m" in branches, str(branches))
    check("worktree kept", wt.exists())
    check("nothing copied", not (repo / ".ai" / "plans").exists())

@repo_case
def a_dry_run_on_a_squash_merged_branch_would_be_deleted(root, repo):
    wt = add_worktree(repo, "feat/dry-s")
    write(wt / "src" / "s.js", "export const s = 1;\n")
    git(wt, "add", ".")
    commit_on(wt, "s")
    git(repo, "merge", "--squash", "-q", "feat/dry-s")
    commit_on(repo, "squashed feat/dry-s")
    result = run("--dry-run", "--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("would be deleted, squashed as",
          "branch    would be deleted (squashed as" in result.stdout, result.stdout)
    branches = git(repo, "branch", "--format=%(refname:short)").stdout.split()
    check("branch still exists", "feat/dry-s" in branches, str(branches))
    check("worktree kept", wt.exists())

@repo_case
def a_dry_run_on_a_rebased_branch_would_be_deleted_same_tree(root, repo):
    wt = add_worktree(repo, "feat/dry-rb")
    write(wt / "src" / "rb1.js", "export const rb1 = 1;\n")
    git(wt, "add", ".")
    commit_on(wt, "rb1")
    write(wt / "src" / "rb2.js", "export const rb2 = 2;\n")
    git(wt, "add", ".")
    commit_on(wt, "rb2")
    write(repo / "src" / "rb1.js", "export const rb1 = 1;\n")
    git(repo, "add", ".")
    commit_on(repo, "rb1 rebased")
    write(repo / "src" / "rb2.js", "export const rb2 = 2;\n")
    git(repo, "add", ".")
    commit_on(repo, "rb2 rebased")
    ancestry = subprocess.run(
        ["git", "merge-base", "--is-ancestor", "feat/dry-rb", "main"],
        cwd=str(repo), capture_output=True).returncode
    check("ancestry alone refuses", ancestry != 0, "ancestry unexpectedly passed")
    result = run("--dry-run", "--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("would be deleted, same tree",
          "branch    would be deleted (same tree as main)" in result.stdout, result.stdout)
    branches = git(repo, "branch", "--format=%(refname:short)").stdout.split()
    check("branch still exists", "feat/dry-rb" in branches, str(branches))
    check("worktree kept", wt.exists())

@repo_case
def a_dry_run_on_an_unmerged_branch_is_kept(root, repo):
    wt = add_worktree(repo, "feat/dry-u")
    write(wt / "src" / "u.js", "export const u = 3;\n")
    git(wt, "add", ".")
    commit_on(wt, "u")
    result = run("--dry-run", "--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("would be kept with the reason",
          "branch    would be kept (content not on main)" in result.stdout, result.stdout)
    check("no failed delete reported",
          "would be failed" not in result.stdout and "branch    failed" not in result.stdout,
          result.stdout)
    branches = git(repo, "branch", "--format=%(refname:short)").stdout.split()
    check("branch still exists", "feat/dry-u" in branches, str(branches))

@repo_case
def a_dry_run_on_a_remote_squash_would_be_deleted(root, repo):
    wt = add_worktree(repo, "feat/dry-remote")
    write(wt / "src" / "r.js", "export const r = 1;\n")
    git(wt, "add", ".")
    commit_on(wt, "r")
    git(repo, "merge", "--squash", "-q", "feat/dry-remote")
    commit_on(repo, "squashed feat/dry-remote")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(repo, "reset", "--hard", "-q", "HEAD~1")
    result = run("--dry-run", "--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("would be deleted, squashed as",
          "branch    would be deleted (squashed as" in result.stdout, result.stdout)
    check("names the remote ref", "on origin/main" in result.stdout, result.stdout)
    branches = git(repo, "branch", "--format=%(refname:short)").stdout.split()
    check("branch still exists", "feat/dry-remote" in branches, str(branches))

@repo_case
def a_dry_run_on_a_detached_worktree_is_kept(root, repo):
    wt = repo / ".worktrees" / "detached"
    git(repo, "worktree", "add", "-q", "--detach", str(wt))
    result = run("--dry-run", "--delete-branch", str(wt), cwd=repo)
    check("exit 0", result.returncode == 0, result.stdout + result.stderr)
    check("would be kept, detached",
          "branch    would be kept (detached HEAD)" in result.stdout, result.stdout)
    check("worktree kept", wt.exists())

@repo_case
def a_dry_run_with_blocked_content_keeps_the_branch(root, repo):
    wt = add_worktree(repo, "feat/dry-blocked")
    write(wt / "src" / "new.js", "export const n = 1;\n")
    result = run("--dry-run", "--delete-branch", str(wt), cwd=repo)
    check("exit 4", result.returncode == 4, result.stdout + result.stderr)
    check("worktree kept", wt.exists())
    check("would be kept, no base",
          "branch    would be kept (no base branch to compare against)" in result.stdout,
          result.stdout)
    branches = git(repo, "branch", "--format=%(refname:short)").stdout.split()
    check("branch still exists", "feat/dry-blocked" in branches, str(branches))

def main():
    for case_fn in [copies_ignored_state_and_removes_the_worktree,
                    study_is_swept_because_it_is_never_shared,
                    an_identical_file_is_counted_and_skipped,
                    a_link_to_the_main_agent_dir_counts_as_identical,
                    a_link_to_another_dir_is_refused,
                    a_differing_file_lands_in_the_conflict_directory,
                    a_conflict_outside_ai_blocks_the_removal,
                    a_tracked_modification_blocks_the_removal,
                    untracked_branch_content_blocks_the_removal,
                    the_branch_form_resolves_the_worktree,
                    an_unknown_branch_is_an_error,
                    a_dry_run_writes_nothing,
                    the_keep_flag_preserves_the_directory,
                    a_second_run_copies_nothing,
                    without_uvx_the_run_fails_naming_uvx,
                    a_failing_uvx_run_fails_naming_uvx,
                    a_relocated_kind_is_swept,
                    an_environment_override_decides_the_sweep,
                    a_plan_pack_is_swept_from_its_default_directory,
                    the_main_checkout_is_refused,
                    a_merged_branch_is_deleted,
                    a_squash_merged_branch_is_deleted,
                    a_rebased_two_commit_merge_is_deleted,
                    only_the_first_rebased_commit_landed_is_kept,
                    a_squash_onto_a_moved_base_is_deleted,
                    a_partial_squash_is_kept,
                    a_branch_that_gained_a_commit_after_the_squash_is_kept,
                    an_empty_branch_does_not_crash_the_patch_id_lookup,
                    a_squash_on_the_remote_with_a_stale_local_base_is_deleted,
                    a_branch_merged_nowhere_with_a_stale_base_is_told_to_pull,
                    an_unmerged_branch_is_kept,
                    a_dry_run_on_a_merged_branch_would_be_deleted,
                    a_dry_run_on_a_squash_merged_branch_would_be_deleted,
                    a_dry_run_on_a_rebased_branch_would_be_deleted_same_tree,
                    a_dry_run_on_an_unmerged_branch_is_kept,
                    a_dry_run_on_a_remote_squash_would_be_deleted,
                    a_dry_run_on_a_detached_worktree_is_kept,
                    a_dry_run_with_blocked_content_keeps_the_branch,
                    a_unique_spec_refuses_removal,
                    the_run_after_a_refusal_clears_as_identical,
                    a_published_spec_clears_the_guard,
                    a_spec_without_spec_in_refuses,
                    a_sealed_plan_clears_the_guard,
                    a_plan_without_a_seal_refuses,
                    a_unique_evidence_file_refuses,
                    a_waived_manifest_listing_clears,
                    a_commented_manifest_line_does_not_clear,
                    a_dry_run_refuses_on_uncleared_artefacts,
                    keep_worktree_reports_uncleared_and_exits_zero]:
        case_fn()
    print()
    if failures:
        print(f"{len(failures)} of {checks[0]} checks failed: {', '.join(failures)}")
        return 1
    print(f"{checks[0]} checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
