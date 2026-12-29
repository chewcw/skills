#!/usr/bin/env python3
"""A tiny stand-in for `gh` that keeps state in a JSON file.

Enough of the CLI surface for the work-queue tool: label create/list/delete, issue
view/list/edit/comment/close, and repo view. `--jq EXPR` is handed to the real jq, the
same way gh does. FAKEGH_DROP_LABELS makes `--add-label` silently do nothing, which
is how we test the read-back. FAKEGH_DROP_BODY makes `issue edit` report success
without changing the body. FAKEGH_DROP_COMMENTS makes `issue comment` report
success without adding the comment. FAKEGH_DROP_DEPS makes an edge write report
success and store nothing. FAKEGH_DROP_SUBISSUES makes a sub-issue write report
success without adding the child. FAKEGH_NO_REPO makes `repo view` fail, which is how we
test the no-tracker exit. FAKEGH_FAIL_LABEL names one label whose create exits 4 with a 403 message; FAKEGH_FAIL_LABEL_TIMES is how many attempts fail first (default 1).
FAKEGH_EDIT_FAIL makes every label edit exit 4. FAKEGH_EDIT_FAIL_TIMES makes the first N label edits exit 124.
FAKEGH_STALE_LABEL_READS serves pre-edit labels for the first N issue views after a label edit.
FAKEGH_SLEEP_ONCE makes the first label list call sleep that many seconds.
FAKEGH_FAIL_READS names one failing read: `parent` fails the parent read, `sub-issues` fails the child-list read, and `dependencies` fails the linked-blocker read.
FAKEGH_FAIL_PROJECT fails the two board mutations (addProjectV2ItemById and updateProjectV2ItemFieldValue) while board reads still answer, the write/sync outage the repair tests use.
FAKEGH_NO_DATA makes every GraphQL reply lack the data key, which is how we test the backend read-failure path.
FAKEGH_FLAT_ITEM makes item reads answer with the flat item shape instead of the GraphQL shape.
GraphQL operations are keyed off the query text: the real mutation and query
names, with `optionId` for the shared update mutation, `items(first` for
real item reads (the flat shape only under FAKEGH_FLAT_ITEM), and
`fields(first` for field reads. The setAssignees operation stays unused:
the backend must not send it, because GitHub mirrors issue assignees onto
the board item itself, and this fake mirrors them the same way.
The fake matches plain words, not the real search syntax.
"""
import json
import os
import subprocess
import sys
import time

STATE = os.environ["FAKEGH_STATE"]
DROP = set(filter(None, os.environ.get("FAKEGH_DROP_LABELS", "").split(",")))
DROP_BODY = bool(os.environ.get("FAKEGH_DROP_BODY"))
DROP_DEPS = bool(os.environ.get("FAKEGH_DROP_DEPS"))
DROP_SUBISSUES = bool(os.environ.get("FAKEGH_DROP_SUBISSUES"))
FAIL_LABEL = os.environ.get("FAKEGH_FAIL_LABEL", "")
FAIL_LABEL_TIMES = int(os.environ.get("FAKEGH_FAIL_LABEL_TIMES") or 1)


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


def fail(msg, code=1):
    sys.stderr.write(msg + "\n")
    sys.exit(code)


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
            out_.extend(part for part in args[i + 1].split(",") if part)
    return out_


def jq_of(args):
    return opt(args, "--jq", opt(args, "-q"))


def comment_json(c):
    return {"id": c["id"], "body": c["body"], "user": {"login": c["author"]}}


def add_comment(d, issue, body, author):
    d["next_comment"] = d.get("next_comment", 0) + 1
    issue["comments"].append({"id": d["next_comment"], "body": body, "author": author})


def default_fields():
    """The board fields a project starts with, when the state has none."""
    return [
        {"id": "PVTF_status", "name": "Status", "options": [
            {"id": "opt_spec", "name": "Agent: Spec"},
            {"id": "opt_plan", "name": "Agent: Plan"},
            {"id": "opt_build", "name": "Agent: Build"},
            {"id": "opt_triage", "name": "Human: Triage"},
        ]},
        {"id": "PVTF_assignees", "name": "Assignees"},
        {"id": "PVTF_estimate", "name": "Estimate"},
        {"id": "PVTF_release", "name": "Release"},
    ]


def item_graphql(item, project, number=None, url=None):
    """A flat board item as the real item query reads it: id, content, fieldValues."""
    nodes = []
    status = item.get("status")
    if status:
        option_id = ""
        for field in project.get("fields", default_fields()):
            if (field.get("name") or "").lower() == "status":
                for option in field.get("options") or []:
                    if option.get("name") == status:
                        option_id = option.get("id") or ""
        nodes.append({"name": status, "optionId": option_id, "field": {"name": "Status"}})
    if item.get("estimate") is not None:
        nodes.append({"number": item["estimate"], "field": {"name": "Estimate"}})
    if item.get("release"):
        nodes.append({"text": item["release"], "field": {"name": "Release"}})
    try:
        content_number = int(number)
    except (TypeError, ValueError):
        content_number = number
    content = {"number": content_number,
               "url": url or ("https://github.com/o/r/issues/" + str(number) if number is not None else "")}
    return {"id": item.get("item_id") or "", "content": content, "fieldValues": {"nodes": nodes}}


def issue_id(i):
    """A seeded issue's tracker id. It is not the number, and it does not change."""
    return i.get("id", 900000 + i["number"])


def issue_json(i):
    return {
        "id": issue_id(i),
        "number": i["number"],
        "state": i["state"],
        "title": i["title"],
        "body": i["body"],
        "labels": [{"name": x} for x in i["labels"]],
        "assignees": [{"login": x} for x in i["assignees"]],
        "comments": [{"body": c["body"]} for c in i["comments"]],
        "url": f"https://github.com/o/r/issues/{i['number']}",
    }


def main():
    a = sys.argv[1:]
    log = os.environ.get("FAKEGH_LOG")
    if log:
        with open(log, "a") as f:
            f.write(" ".join(a) + "\n")
    d = load()
    FAILS = set(filter(None, os.environ.get("FAKEGH_FAIL_READS", "").split(",")))

    if a[:2] == ["auth", "status"]:
        scopes = os.environ.get("FAKEGH_SCOPES")
        if scopes:
            # The real gh shape: an indented bullet, each scope quoted alone.
            parts = [s.strip() for s in scopes.split(",") if s.strip()]
            sys.stderr.write(
                "  - Token scopes: " + ", ".join("'" + s + "'" for s in parts) + "\n"
            )
        sys.exit(0)

    if a[:2] == ["repo", "view"]:
        if os.environ.get("FAKEGH_NO_REPO"):
            fail("no git remotes found")
        out({"nameWithOwner": "o/r",
             "defaultBranchRef": {"name": os.environ.get("FAKEGH_DEFAULT_BRANCH", "main")}}, jq_of(a))

    if a[:2] == ["api", "user"]:
        if "login" in FAILS:
            fail("fake gh: forced read failure (login)")
        out({"login": os.environ.get("FAKEGH_LOGIN", "chew-test")}, jq_of(a))

    if a[:1] == ["api"]:
        rest = [x for x in a[1:] if x != "--paginate"]
        method = "GET"
        if "-X" in rest:
            i = rest.index("-X")
            method = rest[i + 1]
            rest = rest[:i] + rest[i + 2:]
        fields = {}
        if "-f" in rest:
            i = rest.index("-f")
            key, _, value = rest[i + 1].partition("=")
            fields[key] = value
            rest = rest[:i] + rest[i + 2:]
        payload = {}
        if "--input" in rest:
            i = rest.index("--input")
            payload = json.loads(sys.stdin.read() or "{}")
            rest = rest[:i] + rest[i + 2:]
        if rest and rest[0] == "graphql":
            if os.environ.get("FAKEGH_NO_DATA"):
                out({})
            if not isinstance(payload, dict):
                payload = {}
            query = payload.get("query") or ""
            variables = payload.get("variables") or {}
            project = d.setdefault("project", {"items": {}})
            project.setdefault("items", {})
            if "addProjectV2ItemById" in query:
                if os.environ.get("FAKEGH_FAIL_PROJECT"):
                    fail("fake gh: project board unavailable")
                number = str(variables.get("issueNumber"))
                if not variables.get("contentId"):
                    fail("fake gh: addProjectV2ItemById needs a contentId")
                if number not in project["items"]:
                    created = find(d, number)
                    project["items"][number] = {"item_id": "PVTI_" + number, "status": None, "estimate": None, "release": None, "assignees": list(created["assignees"]) if created else []}
                    save(d)
                project.setdefault("mutations", []).append(
                    {"operation": "addItem", "projectId": variables.get("projectId"), "contentId": variables.get("contentId")})
                save(d)
                out({"data": {"addProjectV2ItemById": {"item": {"id": project["items"][number]["item_id"]}}}})
            elif "updateProjectV2ItemFieldValue" in query:
                if os.environ.get("FAKEGH_FAIL_PROJECT"):
                    fail("fake gh: project board unavailable")
                number = str(variables.get("issueNumber"))
                item = project["items"].get(number)
                if item is None:
                    fail("fake gh: no board item for issue " + number)
                record = {"projectId": variables.get("projectId"), "itemId": item["item_id"], "fieldId": variables.get("fieldId")}
                if "optionId" in variables:
                    name = None
                    for field in project.get("fields", default_fields()):
                        for option in field.get("options") or []:
                            if option.get("id") == variables.get("optionId"):
                                name = option.get("name")
                    if name is None:
                        fail("fake gh: unknown optionId " + str(variables.get("optionId")))
                    item["status"] = name
                    record["operation"] = "setStatus"
                    record["optionId"] = variables.get("optionId")
                else:
                    logins = list(variables.get("logins") or [])
                    item["assignees"] = logins
                    record["operation"] = "setAssignees"
                    record["logins"] = logins
                project.setdefault("mutations", []).append(record)
                save(d)
                out({"data": {"updateProjectV2ItemFieldValue": {"projectV2Item": {"id": item["item_id"]}}}})
            elif "fieldValues" in query:
                number = str(variables.get("issueNumber"))
                item = project["items"].get(number)
                if os.environ.get("FAKEGH_FLAT_ITEM"):
                    # The flat item shape the seeded fake state uses.
                    if item is None:
                        out({"data": {"organization": {"projectV2": {"item": None}}}})
                    out({"data": {"projectItem": item}})
                elif "items(first" in query:
                    # The real shape: every item, matched by the caller on
                    # content number and url.
                    def node_number(k):
                        try:
                            return int(k)
                        except (TypeError, ValueError):
                            return 0
                    nodes = []
                    for key in sorted(project["items"], key=node_number):
                        issue = find(d, key)
                        url = issue_json(issue)["url"] if issue else "https://github.com/o/r/issues/" + str(key)
                        nodes.append(item_graphql(project["items"][key], project, number=key, url=url))
                    out({"data": {"organization": {"projectV2": {"items": {"nodes": nodes}}}}})
                elif item is None:
                    out({"data": {"organization": {"projectV2": {"item": None}}}})
                else:
                    out({"data": {"organization": {"projectV2": {"item": item_graphql(item, project, number=number)}}}})
            elif "fields(first" in query:
                fields = project.get("fields", default_fields())
                if not project.get("id"):
                    project["id"] = "PVT_" + str(variables.get("number"))
                out({"data": {"organization": {"projectV2": {"id": project["id"], "fields": {"nodes": fields}}}}})
            else:
                fail("fake gh: unknown graphql query: " + str(query)[:80])
        path = rest[0].split("?")[0]
        parts = path.split("/")
        if parts[:1] != ["repos"] or len(parts) < 5 or parts[3] != "issues":
            fail("fake gh: unsupported api path: " + path)
        if len(parts) == 5:
            i = find(d, parts[4])
            if not i:
                fail("Not Found")
            out(issue_json(i), jq_of(a))
        if parts[4] == "comments":
            # repos/o/r/issues/comments/<id>
            cid = int(parts[5])
            for i in d["issues"]:
                for c in i["comments"]:
                    if c["id"] == cid:
                        if method == "PATCH":
                            c["body"] = fields.get("body", c["body"])
                            save(d)
                        out(comment_json(c), jq_of(a))
            fail("Not Found")
        if len(parts) >= 7 and parts[5] == "dependencies" and parts[6] == "blocked_by":
            issue = find(d, parts[4])
            if issue is None:
                fail("Not Found")
            if method == "GET" and "dependencies" in FAILS:
                fail("fake gh: forced read failure (dependencies)")
            edges = issue.setdefault("blocked_by", [])
            if method == "POST":
                target = payload.get("issue_id")
                blocking = next((i["number"] for i in d["issues"] if issue_id(i) == target), None)
                if blocking is None:
                    fail("fake gh: unknown issue_id " + str(target))
                if not DROP_DEPS and blocking not in edges:
                    edges.append(blocking)
                    save(d)
            out([issue_json(find(d, x)) for x in edges], jq_of(a))
        if len(parts) >= 6 and parts[5] == "sub_issues":
            issue = find(d, parts[4])
            if issue is None:
                fail("Not Found")
            if method == "GET" and "sub-issues" in FAILS:
                fail("fake gh: forced read failure (sub-issues)")
            children = issue.setdefault("children", [])
            if method == "POST":
                target = payload.get("sub_issue_id")
                child = next((i["number"] for i in d["issues"] if issue_id(i) == target), None)
                if child is None:
                    fail("fake gh: unknown sub_issue_id " + str(target))
                elsewhere = any(child in x.get("children", []) and x is not issue
                                for x in d["issues"])
                if elsewhere:
                    fail("fake gh: issue already has a parent", 422)
                if not DROP_SUBISSUES and child not in children:
                    children.append(child)
                    save(d)
            out([issue_json(find(d, x)) for x in children], jq_of(a))
        if len(parts) >= 6 and parts[5] == "parent":
            if "parent" in FAILS:
                fail("fake gh: forced read failure (parent)")
            issue = find(d, parts[4])
            if issue is None:
                fail("Not Found")
            keeper = next((i for i in d["issues"]
                           if issue["number"] in i.get("children", [])), None)
            if keeper is None:
                fail("gh: No parent issue found (HTTP 404)")
            out(issue_json(keeper), jq_of(a))
        # repos/o/r/issues/<n>/comments
        if "comments" in FAILS and method == "GET":
            fail("fake gh: forced read failure (comments)")
        i = find(d, parts[4])
        if not i:
            fail("Not Found")
        out([comment_json(c) for c in i["comments"]], jq_of(a))

    if a[:2] == ["label", "create"]:
        name = a[2]
        if name == FAIL_LABEL and d.get("_label_failures", 0) < FAIL_LABEL_TIMES:
            d["_label_failures"] = d.get("_label_failures", 0) + 1
            save(d)
            fail("HTTP 403: Resource not accessible by integration", 4)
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
        if "label-list" in FAILS:
            fail("fake gh: forced read failure (label-list)")
        sleep_once = float(os.environ.get("FAKEGH_SLEEP_ONCE") or 0)
        if sleep_once and not d.get("_slept_label_list"):
            d["_slept_label_list"] = True
            save(d)
            time.sleep(sleep_once)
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
            # get_issue fetches the whole record in one call, so a failure of
            # the labels, body, title, or assignees shape fails the view.
            # The comments shape fails only the comments API read, so a test
            # can drive the comment-count branch with working issue views.
            for shape in ("labels", "body", "title", "assignees"):
                if shape in FAILS:
                    fail(f"fake gh: forced read failure ({shape})")
            i = find(d, a[2])
            if not i:
                fail("GraphQL: Could not resolve to an Issue with the number of %s." % a[2])
            item = issue_json(i)
            stale = d.get("_stale_labels", {}).get(str(i["number"]))
            if stale and stale["left"] > 0:
                item["labels"] = [{"name": name} for name in stale["labels"]]
                stale["left"] -= 1
                if stale["left"] == 0:
                    d["_stale_labels"].pop(str(i["number"]))
                save(d)
            json_fields = opt(a, "--json")
            if json_fields:
                keys = [k.strip() for k in json_fields.split(",") if k.strip()]
                item = {k: item.get(k) for k in keys}
            out(item, jq_of(a))

        if sub == "list":
            if "issue-list" in FAILS:
                fail("fake gh: forced read failure (issue-list)")
            state = opt(a, "--state", "open")
            label = opt(a, "--label")
            search = opt(a, "--search")
            items = []
            for i in d["issues"]:
                if state == "open" and i["state"] != "OPEN":
                    continue
                if state == "closed" and i["state"] != "CLOSED":
                    continue
                if label and label not in i["labels"]:
                    continue
                text = (i["title"] + "\n" + i["body"]).lower()
                if search and any(word not in text for word in search.lower().split()):
                    continue
                items.append(issue_json(i))
            json_fields = opt(a, "--json")
            if json_fields:
                keys = [k.strip() for k in json_fields.split(",") if k.strip()]
                items = [{k: item.get(k) for k in keys} for item in items]
            limit = opt(a, "--limit")
            out(items[: int(limit)] if limit else items, jq_of(a))

        if sub == "edit":
            i = find(d, a[2])
            if not i:
                fail("GraphQL: Could not resolve to an Issue with the number of %s." % a[2])
            if opts(a, "--add-label") or opts(a, "--remove-label"):
                failures = d.get("_edit_failures", 0)
                fail_times = int(os.environ.get("FAKEGH_EDIT_FAIL_TIMES") or 0)
                if os.environ.get("FAKEGH_EDIT_FAIL"):
                    d["_edit_failures"] = failures + 1
                    save(d)
                    fail("fake gh: forced edit failure", 4)
                if failures < fail_times:
                    d["_edit_failures"] = failures + 1
                    save(d)
                    fail("fake gh: forced edit timeout", 124)
                stale = int(os.environ.get("FAKEGH_STALE_LABEL_READS") or 0)
                if stale:
                    d.setdefault("_stale_labels", {})[str(i["number"])] = {"labels": list(i["labels"]), "left": stale}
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
            # GitHub mirrors issue assignees onto the board item itself.
            if opts(a, "--add-assignee") or opts(a, "--remove-assignee"):
                board_item = d.get("project", {}).get("items", {}).get(str(i["number"]))
                if board_item is not None:
                    board_item["assignees"] = list(i["assignees"])
            if "--body" in a or "--body-file" in a:
                body = opt(a, "--body")
                if body is None:
                    bf = opt(a, "--body-file")
                    body = open(bf).read() if bf else ""
                if not DROP_BODY:
                    i["body"] = body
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
            if not os.environ.get("FAKEGH_DROP_COMMENTS"):
                add_comment(d, i, body, os.environ.get("FAKEGH_LOGIN", "chew-test"))
                inject = os.environ.get("FAKEGH_INJECT_CLAIM")
                if inject and body.startswith("claim:"):
                    add_comment(d, i, "claim: %s 2026-01-01T00:00:00Z otherhost" % inject, inject)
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

    if a[:2] == ["pr", "view"]:
        num = int(a[2])
        for p in d.get("prs", []):
            if p["number"] == num:
                out(p, jq_of(a))
        fail("GraphQL: Could not resolve to a PullRequest with the number of %s." % a[2])

    if a[:2] == ["pr", "checks"]:
        mode = os.environ.get("FAKEGH_CHECKS", "green")
        d["checks_calls"] = d.get("checks_calls", 0) + 1
        save(d)
        calls = d["checks_calls"]
        if mode == "green":
            out([{"bucket": "pass", "name": "suite", "link": ""}])
        if mode == "red":
            out([{"bucket": "pass", "name": "suite", "link": ""},
                 {"bucket": "fail", "name": "lint", "link": ""}])
        if mode == "pending":
            out([{"bucket": "pending", "name": "suite", "link": ""}])
        if mode == "empty":
            out([])
        # Pending on the first call, green after that, so a short wait can pass.
        out([{"bucket": "pending", "name": "suite", "link": ""}] if calls < 2
            else [{"bucket": "pass", "name": "suite", "link": ""}])

    fail("fake gh: unsupported command: " + " ".join(a))


if __name__ == "__main__":
    main()
