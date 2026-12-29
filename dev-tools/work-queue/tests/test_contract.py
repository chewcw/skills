# dev-tools/work-queue/tests/test_contract.py
"""One assertion list, run against whichever backend the argument names.

    python3 tests/test_contract.py memory
    python3 tests/test_contract.py github     (needs tests/fake_gh.py on PATH as `gh` and FAKEGH_STATE set; exits 2 otherwise)

The list states what any tracker must do. A backend that fails here cannot be swapped in.
"""

import json
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from memory_tracker import MemoryTracker  # noqa: E402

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


def require_fake_gh():
    here = os.path.dirname(os.path.abspath(__file__))
    fake = os.path.realpath(os.path.join(here, "fake_gh.py"))
    missing = []
    if not os.environ.get("FAKEGH_STATE"):
        missing.append("FAKEGH_STATE is not set")
    found = shutil.which("gh")
    if not found:
        missing.append("gh is not on PATH")
    else:
        resolved = os.path.realpath(found)
        matched = resolved == fake
        if not matched:
            try:
                with open(found, encoding="utf-8", errors="replace") as f:
                    text = f.read()
            except OSError:
                text = ""
            matched = fake in text or os.path.join(here, "fake_gh.py") in text
        if not matched:
            missing.append("gh on PATH is not the fake wrapper for tests/fake_gh.py")
    if missing:
        sys.stderr.write(
            "refusing to run the github contract: "
            + ", ".join(missing)
            + ". Run tests/test.sh.\n"
        )
        sys.exit(2)


def build(which, drop_labels=False):
    """The backend under test. The fault switch mirrors FAKEGH_DROP_LABELS."""
    if which == "memory":
        t = MemoryTracker(drop_labels={"probe:dropped"} if drop_labels else set())
        if 2 not in t.issues:
            t.issues[2] = {"number": 2, "state": "open", "title": "seed", "body": "",
                           "labels": [], "assignees": [], "url": "https://example.test/2", "comments": []}
        return t
    require_fake_gh()
    os.environ["FAKEGH_DROP_LABELS"] = "probe:dropped" if drop_labels else ""
    from work_queue.github import GitHubTracker

    return GitHubTracker()


def fingerprint(t):
    """Provider-neutral state: what any backend can be asked for."""
    return json.dumps([t.list_issues(state="all"), t.label_names()], sort_keys=True, default=str)


def run(t):
    check("preflight returns without exiting", t.preflight(), None)

    t.ensure_label("probe:one", "ededed", "a probe label", False)
    check("ensure_label makes the label readable", "probe:one" in (t.label_names() or []), True)

    number = t.create_issue("contract probe", "## Outcome\nx\n", False)
    check("create_issue returns a number", str(number).isdigit(), True)

    issue = t.get_issue(number)
    check("a new issue reads back", issue["number"], int(number))
    check("a new issue is open and lowercase", issue["state"], "open")
    check("open_issue_numbers lists the open issue", int(number) in (t.open_issue_numbers() or []), True)
    check("labels are names", all(isinstance(l, str) for l in issue["labels"]), True)

    t.add_label(number, "probe:one", False)
    check("add_label lands", "probe:one" in t.get_issue(number)["labels"], True)
    t.remove_label(number, "probe:one", False)
    check("remove_label lands", "probe:one" in t.get_issue(number)["labels"], False)
    t.ensure_label("probe:two", "ededed", "a probe label", False)
    t.ensure_label("probe:three", "ededed", "a probe label", False)
    t.edit_labels(number, ["probe:one", "probe:two"], [], False)
    check("edit_labels adds both labels", sorted(t.get_issue(number)["labels"]) == ["probe:one", "probe:two"], True)
    t.edit_labels(number, [], ["probe:one"], False)
    check("edit_labels removes one label", t.get_issue(number)["labels"] == ["probe:two"], True)
    t.edit_labels(number, ["probe:three"], ["probe:two"], False)
    check("edit_labels swaps in one call", sorted(t.get_issue(number)["labels"]) == ["probe:three"], True)
    t.edit_labels(number, ["probe:one"], ["probe:three"], True)
    check("a dry edit_labels writes nothing", t.get_issue(number)["labels"] == ["probe:three"], True)

    t.add_assignee(number, "chew-test", False)
    check("add_assignee lands", "chew-test" in t.get_issue(number)["assignees"], True)
    t.remove_assignee(number, "chew-test", False)
    check("remove_assignee lands", "chew-test" in t.get_issue(number)["assignees"], False)

    blocker = int(t.create_issue("contract blocking probe", "## Outcome\nb\n", False))
    t.link_dependency(number, blocker, False)
    check("a dependency edge reads back", blocker in (t.linked_blockers(number) or []), True)
    check("an edge is not reversed", number in (t.linked_blockers(blocker) or []), False)
    t.link_dependency(number, blocker, False)
    check("a repeated edge stays one edge", (t.linked_blockers(number) or []).count(blocker), 1)
    check("an issue with no edge has none", t.linked_blockers(blocker), [])

    t.post_comment(number, "first", False)
    t.post_comment(number, "second", False)
    check("comments read oldest first", t.comment_bodies(number), ["first", "second"])
    check("a comment carries its author", t.list_comments(number)[-1]["user"], t.login())

    cid = t.list_comments(number)[-1]["id"]
    t.update_comment(cid, "second, revised", False)
    check("update_comment lands", t.get_comment_body(cid), "second, revised")

    t.set_body(number, "## Outcome\ny\n", False)
    check("set_body lands", t.get_issue(number)["body"], "## Outcome\ny\n")

    for reason in ("done", "wontfix", "dup", "deferred"):
        t.close_issue(number, reason, False)
        check(f"close_issue {reason} closes", t.get_issue(number)["state"], "closed")
        t.reopen_issue(number, False)
        check(f"reopen after {reason} opens", t.get_issue(number)["state"], "open")

    found = t.search_issues("contract probe") or []
    check("search finds the title word", [i["number"] for i in found], [int(number), blocker])
    raw = t.search_raw("contract probe", "open", "number,title") or []
    check("search_raw returns the requested keys", sorted(raw[0].keys()), ["number", "title"])

    hits = t.search_regex(re.compile(r"probe$"), "open", "number") or []
    check("search_regex reads the query as a pattern",
          sorted(i["number"] for i in hits), [int(number), blocker])
    keys = t.search_regex(re.compile(r"blocking"), "open", "number,title") or []
    check("search_regex returns the requested keys", sorted(keys[0].keys()), ["number", "title"])

    pr = t.pr_view(9)
    check("a merged PR reads as merged", pr["state"], "merged")
    check("a PR carries head and base", (pr["head"], pr["base"]), ("feat/pr", "main"))
    check("checks read back", (t.pr_checks(9) or [{}])[0]["bucket"], "pass")
    check("default_branch is a name", isinstance(t.default_branch(), str), True)

    parent = int(t.create_issue("contract parent probe", "## Outcome\np\n", False))
    child = int(t.create_issue("contract child probe", "## Outcome\nc\n", False))
    t.link_parent(child, parent, False)
    check("a child reads back under its parent", child in (t.linked_children(parent) or []), True)
    check("a parent edge is not reversed", parent in (t.linked_children(child) or []), False)
    t.link_parent(child, parent, False)
    check("a repeated parent edge stays one edge", (t.linked_children(parent) or []).count(child), 1)
    check("an issue with no child has none", t.linked_children(child), [])
    check("a child reads back its parent", t.linked_parent(child), parent)
    check("a parent edge is not reversed", t.linked_parent(parent), 0)
    check("an issue with no parent reads as zero", t.linked_parent(number), 0)


def run_dry(t):
    before = fingerprint(t)
    t.create_issue("dry probe", "## Outcome\nz\n", True)
    t.post_comment(1, "dry probe", True)
    t.add_label(1, "probe:one", True)
    t.link_dependency(2, 3, True)
    check("dry run records no edge", t.linked_blockers(2), [])
    check("dry run leaves the tracker untouched", fingerprint(t), before)


def run_fault(which):
    t = build(which, drop_labels=True)
    t.add_label(2, "probe:dropped", False)
    check("a dropped write stays dropped", "probe:dropped" in t.get_issue(2)["labels"], False)


def main(argv):
    which = argv[1] if len(argv) > 1 else "memory"
    t = build(which)
    run(t)
    run_dry(t)
    run_fault(which)
    print(f"{passed} passed, {failed} failed ({which})")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
