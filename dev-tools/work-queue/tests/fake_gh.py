#!/usr/bin/env python3
"""A tiny stand-in for `gh` that keeps state in a JSON file.

Enough of the CLI surface for the work-queue tool: label create/list/delete, issue
view/list/edit/comment/close, and repo view. `--jq EXPR` is handed to the real jq, the
same way gh does. FAKEGH_DROP_LABELS makes `--add-label` silently do nothing, which
is how we test the read-back. FAKEGH_NO_REPO makes `repo view` fail, which is how we
test the no-tracker exit.
"""
import json
import os
import subprocess
import sys

STATE = os.environ["FAKEGH_STATE"]
DROP = set(filter(None, os.environ.get("FAKEGH_DROP_LABELS", "").split(",")))


def load():
    with open(STATE) as f:
        return json.load(f)


def save(d):
    with open(STATE, "w") as f:
        json.dump(d, f, indent=1)


def out(payload, jq=None):
    text = json.dumps(payload)
    if jq:
        p = subprocess.run(["jq", "-r", jq], input=text, text=True, capture_output=True)
        sys.stdout.write(p.stdout)
        if p.returncode != 0:
            sys.stderr.write(p.stderr)
            sys.exit(1)
    else:
        print(text)
    sys.exit(0)


def fail(msg):
    sys.stderr.write(msg + "\n")
    sys.exit(1)


def find(d, n):
    for i in d["issues"]:
        if i["number"] == int(n):
            return i
    return None


def opt(args, flag, default=None):
    if flag in args:
        i = args.index(flag)
        return args[i + 1] if i + 1 < len(args) else ""
    return default


def opts(args, flag):
    out_ = []
    for i, a in enumerate(args):
        if a == flag and i + 1 < len(args):
            out_.append(args[i + 1])
    return out_


def jq_of(args):
    return opt(args, "--jq")


def issue_json(i):
    return {
        "number": i["number"],
        "state": i["state"],
        "title": i["title"],
        "body": i["body"],
        "labels": [{"name": x} for x in i["labels"]],
        "assignees": [{"login": x} for x in i["assignees"]],
        "comments": [{"body": b} for b in i["comments"]],
    }


def main():
    a = sys.argv[1:]
    log = os.environ.get("FAKEGH_LOG")
    if log:
        with open(log, "a") as f:
            f.write(" ".join(a) + "\n")
    d = load()

    if a[:2] == ["auth", "status"]:
        sys.exit(0)

    if a[:2] == ["repo", "view"]:
        if os.environ.get("FAKEGH_NO_REPO"):
            fail("no git remotes found")
        out({"nameWithOwner": "o/r"}, jq_of(a))

    if a[:2] == ["api", "user"]:
        out({"login": os.environ.get("FAKEGH_LOGIN", "chew-test")}, jq_of(a))

    if a[:2] == ["label", "create"]:
        name = a[2]
        color = opt(a, "--color", "ededed")
        desc = opt(a, "--description", "")
        for l in d["labels"]:
            if l["name"] == name:
                l["color"], l["description"] = color, desc
                break
        else:
            d["labels"].append({"name": name, "color": color, "description": desc})
        save(d)
        sys.exit(0)

    if a[:2] == ["label", "list"]:
        items = [{"name": l["name"]} for l in d["labels"]]
        limit = opt(a, "--limit")
        out(items[: int(limit)] if limit else items, jq_of(a))

    if a[:2] == ["label", "delete"]:
        name = a[2]
        d["labels"] = [l for l in d["labels"] if l["name"] != name]
        for i in d["issues"]:
            i["labels"] = [x for x in i["labels"] if x != name]
        save(d)
        sys.exit(0)

    if a[:1] == ["issue"]:
        sub = a[1]

        if sub == "view":
            i = find(d, a[2])
            if not i:
                fail("GraphQL: Could not resolve to an Issue with the number of %s." % a[2])
            out(issue_json(i), jq_of(a))

        if sub == "list":
            state = opt(a, "--state", "open")
            label = opt(a, "--label")
            items = []
            for i in d["issues"]:
                if state == "open" and i["state"] != "OPEN":
                    continue
                if state == "closed" and i["state"] != "CLOSED":
                    continue
                if label and label not in i["labels"]:
                    continue
                items.append(issue_json(i))
            limit = opt(a, "--limit")
            out(items[: int(limit)] if limit else items, jq_of(a))

        if sub == "edit":
            i = find(d, a[2])
            if not i:
                fail("GraphQL: Could not resolve to an Issue with the number of %s." % a[2])
            for name in opts(a, "--add-label"):
                if name not in [l["name"] for l in d["labels"]]:
                    fail("could not add label: '%s' not found" % name)
                if name not in DROP and name not in i["labels"]:
                    i["labels"].append(name)
            for name in opts(a, "--remove-label"):
                if name not in [l["name"] for l in d["labels"]]:
                    fail("could not remove label: '%s' not found" % name)
                i["labels"] = [x for x in i["labels"] if x != name]
            for who in opts(a, "--add-assignee"):
                who = os.environ.get("FAKEGH_LOGIN", "chew-test") if who == "@me" else who
                if who not in i["assignees"]:
                    i["assignees"].append(who)
            for who in opts(a, "--remove-assignee"):
                who = os.environ.get("FAKEGH_LOGIN", "chew-test") if who == "@me" else who
                i["assignees"] = [x for x in i["assignees"] if x != who]
            save(d)
            sys.exit(0)

        if sub == "create":
            title = opt(a, "--title", "")
            body = opt(a, "--body")
            if body is None:
                bf = opt(a, "--body-file")
                body = open(bf).read() if bf else ""
            labels = opts(a, "--label")
            for name in labels:
                if name not in [l["name"] for l in d["labels"]]:
                    fail("could not add label: '%s' not found" % name)
            num = d.get("next", 100)
            d["next"] = num + 1
            d["issues"].append(dict(number=num, state="OPEN", title=title, body=body,
                                    labels=labels, assignees=[], comments=[]))
            save(d)
            print("https://github.com/o/r/issues/%d" % num)
            sys.exit(0)

        if sub == "comment":
            i = find(d, a[2])
            if not i:
                fail("GraphQL: Could not resolve to an Issue with the number of %s." % a[2])
            body = opt(a, "--body")
            if body is None:
                with open(opt(a, "--body-file")) as f:
                    body = f.read()
            i["comments"].append(body)
            inject = os.environ.get("FAKEGH_INJECT_CLAIM")
            if inject and body.startswith("claim:"):
                i["comments"].append("claim: %s 2026-01-01T00:00:00Z otherhost" % inject)
            save(d)
            sys.exit(0)

        if sub == "close":
            i = find(d, a[2])
            if not i:
                fail("GraphQL: Could not resolve to an Issue with the number of %s." % a[2])
            i["state"] = "CLOSED"
            i["state_reason"] = opt(a, "--reason", "completed")
            save(d)
            sys.exit(0)

        if sub == "reopen":
            i = find(d, a[2])
            if not i:
                fail("GraphQL: Could not resolve to an Issue with the number of %s." % a[2])
            i["state"] = "OPEN"
            i["state_reason"] = ""
            save(d)
            sys.exit(0)

    fail("fake gh: unsupported command: " + " ".join(a))


if __name__ == "__main__":
    main()
