#!/usr/bin/env python3
"""Behaviour tests for release_tool.py. Run: python3 scripts/test_release_tool.py"""
from __future__ import annotations
import contextlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "release_tool.py"
CHECKS = [0]
FAILURES = []
STUB_ENV = {}
def check(name, ok, detail=""):
    CHECKS[0] += 1
    if ok:
        print(f"ok {CHECKS[0]} {name}")
    else:
        FAILURES.append(name)
        print(f"FAIL {CHECKS[0]} {name} :: {detail}")
def git(repo, *args):
    return subprocess.run(["git", *args], cwd=str(repo), capture_output=True, text=True)
def must(repo, *args):
    r = git(repo, *args)
    if r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)} failed: {r.stderr}")
    return r.stdout.strip()
def commit(repo, files, message):
    for name, content in files.items():
        path = Path(repo) / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    must(repo, "add", "-A")
    must(repo, "commit", "-q", "-m", message)
    return must(repo, "rev-parse", "HEAD")
def new_work(root, label):
    bare = Path(root) / f"{label}-origin.git"
    work = Path(root) / label
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    work.mkdir(parents=True)
    must(work, "init", "-q", "-b", "main")
    must(work, "config", "user.email", "t@example.invalid")
    must(work, "config", "user.name", "Tester")
    must(work, "remote", "add", "origin", str(bare))
    return work
def layout(work, version="1.2.3", passing=True):
    init = Path(work) / "dev-tools/ai-path/ai_path/__init__.py"
    init.parent.mkdir(parents=True, exist_ok=True)
    init.write_text(f'__version__ = "{version}"\n')
    body = ["#!/usr/bin/env bash", 'check() { [ "$2" = "$3" ]; }',
            f'check "version prints" "{version}" "{version}"',
            "exit 0" if passing else "exit 1"]
    test = Path(work) / "dev-tools/ai-path/tests/test.sh"
    test.parent.mkdir(parents=True, exist_ok=True)
    test.write_text("\n".join(body) + "\n")
    checker_src = HERE.parent / "skills/ship/release/scripts/check_release_tag.py"
    checker_dst = Path(work) / "skills/ship/release/scripts/check_release_tag.py"
    checker_dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(checker_src, checker_dst)
def base_repo(root, label, version="1.2.3", passing=True):
    work = new_work(root, label)
    layout(work, version, passing)
    sha = commit(work, {}, "base")
    must(work, "push", "-q", "origin", "main")
    must(work, "tag", "ai-path-v1.2.3")
    must(work, "push", "-q", "origin", "ai-path-v1.2.3")
    return work, sha
def run_tool(work, *args, env=None):
    full = {**os.environ, **STUB_ENV, **(env or {})}
    return subprocess.run([sys.executable, str(SCRIPT), "--repo", str(work), *args],
                          capture_output=True, text=True, env=full)
def origin_has(work, tag):
    return tag in git(work, "ls-remote", "--tags", "origin").stdout
def head(work):
    return must(work, "rev-parse", "HEAD")
def init_text(work):
    return (Path(work) / "dev-tools/ai-path/ai_path/__init__.py").read_text()
def test_text(work):
    return (Path(work) / "dev-tools/ai-path/tests/test.sh").read_text()
def fake_gh(root):
    script = Path(root) / "fake-gh.sh"
    script.write_text(
        "#!/usr/bin/env bash\n"
        "case \"$1\" in\n"
        "  run) if [ \"$FAKE_GH_RUN_MODE\" = completed ]; then echo '[{\"status\":\"completed\",\"conclusion\":\"success\"}]'; else echo '[{\"status\":\"queued\"}]'; fi ;;\n"
        "  issue) if [ \"$FAKE_GH_MODE\" = fail ]; then exit 1; fi\n"
        "         if [ \"$FAKE_GH_MODE\" = nopr ]; then echo '{\"closedByPullRequestsReferences\":[]}'; exit 0; fi\n"
        "         echo '{\"closedByPullRequestsReferences\":[{\"number\":363}]}' ;;\n"
        "  pr) printf '{\"mergeCommit\":{\"oid\":\"%s\"}}\\n' \"$FAKE_GH_SHA\" ;;\n"
        "esac\n")
    script.chmod(0o755)
    return str(script)
def issue_repo(root, label, bundled=False):
    work = new_work(root, label)
    layout(work, "1.2.2")
    src = HERE.parent / "skills/ship/ship/scripts/verify_release.py"
    dst = Path(work) / "skills/ship/ship/scripts/verify_release.py"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, dst)
    commit(work, {}, "base")
    must(work, "push", "-q", "origin", "main")
    must(work, "tag", "ai-path-v1.2.2")
    must(work, "push", "-q", "origin", "ai-path-v1.2.2")
    a = commit(work, {"work-a.txt": "a\n"}, "slice a work")
    if bundled:
        commit(work, {"work-b.txt": "b\n"}, "slice b work")
        layout(work, "1.2.3")
        commit(work, {}, "release both")
        must(work, "tag", "ai-path-v1.2.3")
        must(work, "push", "-q", "origin", "main")
        must(work, "push", "-q", "origin", "ai-path-v1.2.3")
        return work, a
    layout(work, "1.2.3")
    commit(work, {}, "release a")
    must(work, "tag", "ai-path-v1.2.3")
    must(work, "push", "-q", "origin", "main")
    must(work, "push", "-q", "origin", "ai-path-v1.2.3")
    b = commit(work, {"work-b.txt": "b\n"}, "slice b work")
    layout(work, "1.2.4")
    commit(work, {}, "release b")
    must(work, "tag", "ai-path-v1.2.4")
    must(work, "push", "-q", "origin", "main")
    must(work, "push", "-q", "origin", "ai-path-v1.2.4")
    return work, b
def main():
    with tempfile.TemporaryDirectory(prefix="release-tool-") as tmp:
        gh = fake_gh(tmp)
        pypi = Path(tmp) / "pypi.json"
        pypi.write_text('{"info": {"version": "1.2.3"}}')
        STUB_ENV.update({"RELEASE_TOOL_GH_BIN": gh, "RELEASE_TOOL_PYPI_INDEX_URL": "file://" + str(pypi)})
        env = dict(STUB_ENV)
        work, _ = base_repo(tmp, "dry")
        before = head(work)
        r = run_tool(work, "ai-path", "--bump", "patch")
        check("dry-run is the default and prints the plan", r.returncode == 0 and "to: ai-path-v1.2.4" in r.stdout and "mode: dry-run" in r.stdout, r.stdout + r.stderr)
        check("dry-run changes nothing", init_text(work) == '__version__ = "1.2.3"\n' and head(work) == before and not origin_has(work, "ai-path-v1.2.4") and git(work, "tag", "--list", "ai-path-v1.2.4").stdout.strip() == "")
        must(work, "tag", "ai-path-v9.9.9")
        r = run_tool(work, "ai-path", "--bump", "patch")
        check("a local-only tag refuses the dry run before its plan", r.returncode == 2 and "leg=local-only-tag" in (r.stdout + r.stderr) and "to: ai-path-v1.2.4" not in (r.stdout + r.stderr), r.stdout + r.stderr)
        must(work, "tag", "-d", "ai-path-v9.9.9")
        r = run_tool(work, "ai-path", "--bump", "patch", "--execute")
        files = sorted(must(work, "show", "--name-only", "--format=", "HEAD").splitlines())
        check("execute updates both files and commits only them", r.returncode == 0 and "v1.2.4" in must(work, "log", "-1", "--format=%s") and init_text(work) == '__version__ = "1.2.4"\n' and '"1.2.4"' in test_text(work) and '"1.2.3"' not in test_text(work) and files == ["dev-tools/ai-path/ai_path/__init__.py", "dev-tools/ai-path/tests/test.sh"] and "workflow-run: queued" in r.stdout and "pypi-latest: 1.2.3" in r.stdout, r.stdout + r.stderr)
        check("execute tags and pushes the tag", r.returncode == 0 and origin_has(work, "ai-path-v1.2.4") and "mode: execute" in r.stdout, r.stdout + r.stderr)
        remote_tag = git(work, "ls-remote", "--tags", "origin", "refs/tags/ai-path-v1.2.4").stdout.split()
        check("the pushed origin tag points at the release commit", bool(remote_tag) and remote_tag[0] == head(work), git(work, "ls-remote", "--tags", "origin").stdout + head(work))
        local, _ = base_repo(tmp, "localcand")
        must(local, "tag", "ai-path-v1.2.4")
        r = run_tool(local, "ai-path", "--bump", "patch", "--execute")
        check("a local-only candidate tag refuses execute before any write", r.returncode == 2 and "leg=local-only-tag" in (r.stdout + r.stderr) and init_text(local) == '__version__ = "1.2.3"\n' and not origin_has(local, "ai-path-v1.2.4"), r.stdout + r.stderr)
        check("the refused execute leaves the local candidate tag in place", git(local, "tag", "--list", "ai-path-v1.2.4").stdout.strip() == "ai-path-v1.2.4" and not origin_has(local, "ai-path-v1.2.4"), r.stdout + r.stderr)
        r = run_tool(work, "nope", "--bump", "patch")
        check("an unknown tool exits 2 and lists valid names", r.returncode == 2 and "ai-path" in (r.stdout + r.stderr), r.stdout + r.stderr)
        spec = importlib.util.spec_from_file_location("release_tool", SCRIPT)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        try:
            mod.ensure_candidate_not_on_origin("ai-path-v1.2.4", ["ai-path-v1.2.3", "ai-path-v1.2.4"])
            refuses = False
        except Exception:
            refuses = True
        try:
            mod.ensure_candidate_not_on_origin("ai-path-v1.2.4", ["ai-path-v1.2.3"])
            accepts = True
        except Exception:
            accepts = False
        check("origin candidate guard refuses existing and accepts absent", refuses and accepts, f"refuses={refuses} accepts={accepts}")
        fake_row = ("ai-path", "other_pkg", "dist", "wf.yml", "custom/pkg/__init__.py")
        vf_ok = mod.version_file(Path(tmp) / "repo", fake_row) == Path(tmp) / "repo" / "custom/pkg/__init__.py"
        custom = Path(tmp) / "customrepo" / "custom/pkg/__init__.py"
        custom.parent.mkdir(parents=True, exist_ok=True)
        custom.write_text('__version__ = "1.2.3"\n__version__ = "1.2.4"\n')
        try:
            mod.read_tree_version(Path(tmp) / "customrepo", fake_row)
            version_err = ""
        except (ValueError, OSError) as e:
            version_err = str(e)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mod.print_plan(fake_row, "patch", (1, 2, 3), (1, 2, 4), False)
        plan_out = buf.getvalue()
        check("version file path comes only from the table row", vf_ok and "custom/pkg/__init__.py" in version_err and "  custom/pkg/__init__.py\n" in plan_out and "dev-tools/ai-path/other_pkg/__init__.py" not in version_err + plan_out, f"vf_ok={vf_ok} err={version_err} plan={plan_out}")
        ann, _ = base_repo(tmp, "ann")
        must(ann, "tag", "-a", "ai-path-v9.9.9", "-m", "release")
        must(ann, "push", "-q", "origin", "ai-path-v9.9.9")
        check("remote tag readback peels an annotated tag to its commit", mod.remote_tag_commit(ann, "ai-path-v9.9.9") == head(ann), git(ann, "ls-remote", "origin", "refs/tags/ai-path-v9.9.9").stdout + head(ann))
        failing, _ = base_repo(tmp, "testfail", passing=False)
        fhead = head(failing)
        fin_before = (Path(failing) / "dev-tools/ai-path/ai_path/__init__.py").read_bytes()
        ftest_before = (Path(failing) / "dev-tools/ai-path/tests/test.sh").read_bytes()
        r = run_tool(failing, "ai-path", "--bump", "patch", "--execute")
        check("a test failure exits 3 and restores both files", r.returncode == 3 and (Path(failing) / "dev-tools/ai-path/ai_path/__init__.py").read_bytes() == fin_before and (Path(failing) / "dev-tools/ai-path/tests/test.sh").read_bytes() == ftest_before, r.stdout + r.stderr)
        check("a test failure makes no commit and no tag", head(failing) == fhead and not origin_has(failing, "ai-path-v1.2.4") and git(failing, "tag", "--list", "ai-path-v1.2.4").stdout.strip() == "")
        r = run_tool(failing, "ai-path", "--bump", "patch")
        check("dry-run on a failing-test fixture exits 0 and changes nothing", r.returncode == 0 and "mode: dry-run" in r.stdout and (Path(failing) / "dev-tools/ai-path/ai_path/__init__.py").read_bytes() == fin_before and (Path(failing) / "dev-tools/ai-path/tests/test.sh").read_bytes() == ftest_before and head(failing) == fhead and not origin_has(failing, "ai-path-v1.2.4") and git(failing, "tag", "--list", "ai-path-v1.2.4").stdout.strip() == "", r.stdout + r.stderr)
        ahead, _ = base_repo(tmp, "ahead", version="1.2.9")
        ahead_head = head(ahead)
        ahead_test_before = (Path(ahead) / "dev-tools/ai-path/tests/test.sh").read_bytes()
        r = run_tool(ahead, "ai-path", "--bump", "patch", "--execute")
        aout = r.stdout + r.stderr
        check("a tree version ahead of the computed next fails loud", r.returncode == 2 and "1.2.9" in aout and "leg=version-equality" in aout and "ai-path-v1.2.3" in aout and init_text(ahead) == '__version__ = "1.2.9"\n' and (Path(ahead) / "dev-tools/ai-path/tests/test.sh").read_bytes() == ahead_test_before and head(ahead) == ahead_head and not origin_has(ahead, "ai-path-v1.2.4") and git(ahead, "tag", "--list", "ai-path-v1.2.4").stdout.strip() == "", aout)
        r = run_tool(ahead, "ai-path", "--bump", "patch")
        aout = r.stdout + r.stderr
        check("dry-run refuses a tree version ahead of the computed next", r.returncode == 2 and "1.2.9" in aout and "leg=version-equality" in aout and "ai-path-v1.2.3" in aout and init_text(ahead) == '__version__ = "1.2.9"\n' and (Path(ahead) / "dev-tools/ai-path/tests/test.sh").read_bytes() == ahead_test_before and head(ahead) == ahead_head and not origin_has(ahead, "ai-path-v1.2.4") and git(ahead, "tag", "--list", "ai-path-v1.2.4").stdout.strip() == "", aout)
        dirty, _ = base_repo(tmp, "dirty")
        (Path(dirty) / "dirty.txt").write_text("x\n")
        dirty_head = head(dirty)
        dirty_test_before = (Path(dirty) / "dev-tools/ai-path/tests/test.sh").read_bytes()
        r = run_tool(dirty, "ai-path", "--bump", "patch", "--execute")
        check("a dirty tree refuses execute with no writes", r.returncode == 2 and init_text(dirty) == '__version__ = "1.2.3"\n' and (Path(dirty) / "dev-tools/ai-path/tests/test.sh").read_bytes() == dirty_test_before and head(dirty) == dirty_head and git(dirty, "tag", "--list", "ai-path-v1.2.4").stdout.strip() == "", r.stdout + r.stderr)
        r_dry = run_tool(dirty, "ai-path", "--bump", "patch")
        check("dry-run allows a dirty tree and prints the plan", r_dry.returncode == 0 and "to: ai-path-v1.2.4" in r_dry.stdout and "mode: dry-run" in r_dry.stdout and init_text(dirty) == '__version__ = "1.2.3"\n' and (Path(dirty) / "dev-tools/ai-path/tests/test.sh").read_bytes() == dirty_test_before and head(dirty) == dirty_head, r_dry.stdout + r_dry.stderr)
        partial, _ = base_repo(tmp, "partial")
        partial_head = head(partial)
        partial_init = Path(partial) / "dev-tools/ai-path/ai_path/__init__.py"
        partial_test = Path(partial) / "dev-tools/ai-path/tests/test.sh"
        partial_init_before = partial_init.read_bytes()
        partial_test.chmod(0o444)
        r = run_tool(partial, "ai-path", "--bump", "patch", "--execute")
        partial_test.chmod(0o644)
        check("a partial write restores the first file and exits 2", r.returncode == 2 and partial_init.read_bytes() == partial_init_before and head(partial) == partial_head and not origin_has(partial, "ai-path-v1.2.4") and git(partial, "tag", "--list", "ai-path-v1.2.4").stdout.strip() == "", r.stdout + r.stderr)
        swork, _ = base_repo(tmp, "status")
        r = run_tool(swork, "ai-path", "--status", env=env)
        block = ["tool: ai-path", "version: 1.2.3", "highest-origin-tag: ai-path-v1.2.3", "next-patch: ai-path-v1.2.4", "next-minor: ai-path-v1.3.0", "next-major: ai-path-v2.0.0", "workflow: release-ai-path.yml", "workflow-run: queued", "pypi-latest: 1.2.3"]
        check("status prints the settled block", r.returncode == 0 and all(line in r.stdout.splitlines() for line in block), r.stdout + r.stderr)
        notags = new_work(tmp, "notags")
        layout(notags)
        commit(notags, {}, "base")
        must(notags, "push", "-q", "origin", "main")
        r = run_tool(notags, "ai-path", "--status", env=env)
        check("status with no origin tags prints none and zero-based next values", r.returncode == 0 and "highest-origin-tag: none" in r.stdout and "next-patch: ai-path-v0.0.1" in r.stdout, r.stdout + r.stderr)
        ded, dsha = issue_repo(tmp, "dedicated")
        r = run_tool(ded, "--for-issue", "251", env={**env, "FAKE_GH_MODE": "ok", "FAKE_GH_SHA": dsha})
        check("for-issue answers dedicated on the sibling-shaped fixture", r.returncode == 0 and f"commit: {dsha}" in r.stdout and "ai-path: DEDICATED ai-path-v1.2.4 1.2.4" in r.stdout and "work-queue: UNKNOWN no-matching-origin-tag" in r.stdout, r.stdout + r.stderr)
        bun, bsha = issue_repo(tmp, "bundled", bundled=True)
        r = run_tool(bun, "--for-issue", "251", env={**env, "FAKE_GH_MODE": "ok", "FAKE_GH_SHA": bsha})
        check("for-issue answers bundled for two work commits", r.returncode == 0 and "ai-path: BUNDLED ai-path-v1.2.3 1.2.3" in r.stdout, r.stdout + r.stderr)
        r = run_tool(ded, "--for-issue", "251", env={**env, "FAKE_GH_MODE": "fail", "FAKE_GH_SHA": dsha})
        check("for-issue prints gh-resolution-failed when gh fails", r.returncode == 0 and "UNKNOWN gh-resolution-failed" in r.stdout, r.stdout + r.stderr)
        r = run_tool(ded, "--for-issue", "251", env={**env, "FAKE_GH_MODE": "nopr", "FAKE_GH_SHA": dsha})
        check("for-issue prints no-commit-for-issue with no closing pull request", r.returncode == 0 and "UNKNOWN no-commit-for-issue" in r.stdout, r.stdout + r.stderr)
        allwork = new_work(tmp, "allstatus")
        for tool_name, pkg in [("ai-path", "ai_path"), ("artefact", "artefact"), ("skill-msg", "skill_msg"), ("ste-lint", "ste_lint"), ("work-queue", "work_queue")]:
            p = Path(allwork) / f"dev-tools/{tool_name}/{pkg}/__init__.py"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text('__version__ = "1.2.3"\n')
        commit(allwork, {}, "base")
        must(allwork, "push", "-q", "origin", "main")
        r = run_tool(allwork, "--status", env=env)
        tool_lines = [f"tool: {n}" for n in ["ai-path", "artefact", "skill-msg", "ste-lint", "work-queue"]]
        positions = [r.stdout.find(line) for line in tool_lines]
        check("status without a tool prints all five blocks in order separated by blank lines", r.returncode == 0 and all(p >= 0 for p in positions) and positions == sorted(positions) and r.stdout.count("\n\ntool: ") == 4, r.stdout + r.stderr)
        r = run_tool(swork, "ai-path", "--status", env={**env, "FAKE_GH_RUN_MODE": "completed"})
        check("status prints workflow-run with a conclusion", r.returncode == 0 and "workflow-run: completed/success" in r.stdout, r.stdout + r.stderr)
        r = run_tool(swork, "--for-issue", "251", env={**env, "FAKE_GH_MODE": "ok", "FAKE_GH_SHA": head(swork)})
        check("for-issue without the checker script exits 2", r.returncode == 2 and "checker" in (r.stdout + r.stderr), r.stdout + r.stderr)
        r = run_tool(work, "ai-path", "--bump", "patch", "--preflight")
        check("release preflight flag passes on a clean fixture and changes nothing", r.returncode == 0 and "OK preflight" in r.stdout and "to:" not in r.stdout, r.stdout + r.stderr)
        main_remote = git(work, "ls-remote", "origin", "refs/heads/main").stdout.split()
        check("execute lands the release commit on origin main", bool(main_remote) and main_remote[0] == head(work), r.stdout + r.stderr)
        pushee, _ = base_repo(tmp, "pushee")
        other = Path(tmp) / "pushee-other"
        git(Path(tmp), "clone", "-q", str(Path(tmp) / "pushee-origin.git"), str(other))
        must(other, "config", "user.email", "t@example.invalid"); must(other, "config", "user.name", "Tester")
        Path(other, "other.txt").write_text("other\n")
        must(other, "add", "-A"); must(other, "commit", "-q", "-m", "other work"); must(other, "push", "-q", "origin", "main")
        r = run_tool(pushee, "ai-path", "--bump", "patch", "--execute")
        check("a refused branch push exits 2 with no tag created or pushed", r.returncode == 2 and git(pushee, "tag", "--list", "ai-path-v1.2.4").stdout.strip() == "" and not origin_has(pushee, "ai-path-v1.2.4"), r.stdout + r.stderr)
        must(pushee, "checkout", "-q", "-b", "feature-x")
        feat_init = init_text(pushee)
        feat_head = head(pushee)
        r = run_tool(pushee, "ai-path", "--bump", "patch", "--execute")
        check("execute on a non-default branch refuses before any write", r.returncode == 2 and "not remote default branch main" in r.stderr and init_text(pushee) == feat_init and head(pushee) == feat_head and git(pushee, "tag", "--list", "ai-path-v1.2.4").stdout.strip() == "" and not origin_has(pushee, "ai-path-v1.2.4"), r.stdout + r.stderr)
        must(pushee, "checkout", "-q", "main")
        wf_root = HERE.parent / ".github" / "workflows"
        bindings = {
            "ai-path": ("ai-path-v", "dev-tools/ai-path/ai_path/__init__.py"),
            "artefact": ("artefact-v", "dev-tools/artefact/artefact/__init__.py"),
            "skill-msg": ("skill-msg-v", "dev-tools/skill-msg/skill_msg/__init__.py"),
            "ste-lint": ("ste-lint-v", "dev-tools/ste-lint/ste_lint/__init__.py"),
            "work-queue": ("work-queue-v", "dev-tools/work-queue/work_queue/__init__.py"),
        }
        for tool_name, (prefix, pattern) in bindings.items():
            wf_text = (wf_root / f"release-{tool_name}.yml").read_text()
            needle = f'check_release_tag.py" --repo . --tag-prefix {prefix} --version-file-pattern {pattern} --check-tag' 
            build_pos = wf_text.find("- name: build")
            check(f"{tool_name} workflow runs check-tag before build", needle in wf_text and build_pos >= 0 and wf_text.index(needle) < build_pos, wf_text)
            check(f"{tool_name} workflow passes the tag through env quoted", "TAG: ${{ github.ref_name }}" in wf_text and '--check-tag "$TAG"' in wf_text and "--check-tag ${{ github.ref_name }}" not in wf_text, wf_text)
            check(f"{tool_name} workflow runs the checker from the default branch tree", 'git show "refs/remotes/origin/$default_branch:skills/ship/release/scripts/check_release_tag.py"' in wf_text and "python3 skills/ship/release/scripts/check_release_tag.py" not in wf_text, wf_text)
        gate_text = (wf_root / "gate.yml").read_text()
        check("gate runs the checker tests", "python3 skills/ship/release/scripts/test_check_release_tag.py" in gate_text, gate_text)
        check("gate runs the release tool tests", "python3 scripts/test_release_tool.py" in gate_text, gate_text)
    print(f"{CHECKS[0] - len(FAILURES)} checks passed, {len(FAILURES)} failed")
    return 1 if FAILURES else 0
if __name__ == "__main__":
    raise SystemExit(main())
