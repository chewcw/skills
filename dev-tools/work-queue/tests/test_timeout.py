# dev-tools/work-queue/tests/test_timeout.py
"""A timed-out gh call must look like a failed gh call.

Run with: PYTHONPATH=<dev-tools/work-queue> python3 tests/test_timeout.py
The timeout is faked by raising subprocess.TimeoutExpired from a patched
subprocess.run. No test waits 30 seconds.
"""

import contextlib
import io
import subprocess
import sys

from work_queue import github

passed = 0
failed = 0


def ok(name):
    global passed
    passed += 1
    print(f"  ok   {name}")


def bad(name, why):
    global failed
    failed += 1
    print(f"  FAIL {name} — {why}")


def check(name, got, want):
    ok(name) if got == want else bad(name, f"expected [{want}] got [{got}]")


def timed_out_run(*args, **kwargs):
    raise subprocess.TimeoutExpired(cmd=["gh"], timeout=30)


def call_with_timed_out_gh(fn, *args, **kwargs):
    real_run = github.subprocess.run
    real_which = github.shutil.which
    github.subprocess.run = timed_out_run
    github.shutil.which = lambda _name: "/fake/gh"
    try:
        return fn(*args, **kwargs)
    finally:
        github.subprocess.run = real_run
        github.shutil.which = real_which


def exit_code_of(fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except SystemExit as exc:
        return exc.code
    return None


def main():
    result = call_with_timed_out_gh(github.run, ["auth", "status"])
    check("run() returns non-zero on timeout", result.returncode != 0, True)
    check("run() returns empty stdout on timeout", result.stdout, "")
    check("run() returns empty stderr on timeout", result.stderr, "")
    check("out() returns None on timeout",
          call_with_timed_out_gh(github.out, ["auth", "status"]), None)
    check("json_of() returns None on timeout",
          call_with_timed_out_gh(github.json_of, ["issue", "list"]), None)
    tracker = github.GitHubTracker()
    check("need_gh() exits 2 on timeout",
          exit_code_of(call_with_timed_out_gh, github.need_gh), 2)
    messages = io.StringIO()
    with contextlib.redirect_stderr(messages):
        code = exit_code_of(call_with_timed_out_gh, tracker.ensure_label,
                            "kind:bug", "D73A4A", "A defect: something is wrong", False)
    check("ensure_label() exits 2 on timeout", code, 2)
    check("ensure_label() prints the label message on timeout",
          "could not create or update label 'kind:bug'" in messages.getvalue(), True)
    messages = io.StringIO()
    with contextlib.redirect_stderr(messages):
        code = exit_code_of(call_with_timed_out_gh, tracker.list_comments, 2)
    check("list_comments() exits 2 on timeout", code, 2)
    check("list_comments() prints the comments message on timeout",
          "could not read the comments on #2" in messages.getvalue(), True)
    print(f"{passed} passed, {failed} failed (timeout)")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
