# dev-tools/work-queue/tests/memory_tracker.py
"""An in-process tracker, so the contract can be run without a subprocess or a network.

It exists to prove the protocol is satisfiable by something that is not GitHub. It is
a test fixture and is never registered in tracker.BACKENDS.
"""

from work_queue.tracker import matches

STATES = {"done": "completed", "wontfix": "not planned", "dup": "duplicate", "deferred": "not planned"}


class MemoryTracker:
    def __init__(self, drop_labels=False):
        self.drop_labels = drop_labels
        self.issues = {}
        self.labels = []
        self.prs = {9: {"number": 9, "state": "merged", "head": "feat/pr", "base": "main"}}
        self.checks = {9: [{"bucket": "pass", "name": "suite", "link": ""}]}
        self.dependencies = {}
        self.children = {}
        self.next_issue = 100
        self.next_comment = 0

    def preflight(self):
        return None

    def create_issue(self, title, body, dry):
        if dry:
            return ""
        number = self.next_issue
        self.next_issue += 1
        self.issues[number] = {"number": number, "state": "open", "title": title, "body": body,
                               "labels": [], "assignees": [], "url": f"https://example.test/{number}"}
        return str(number)

    def list_issues(self, state="open", label=None):
        return [dict(i, labels=list(i["labels"]), assignees=list(i["assignees"]))
                for i in self.issues.values()
                if (state == "all" or i["state"] == state)
                and (label is None or label in i["labels"])]

    def open_issue_numbers(self):
        return [i["number"] for i in self.issues.values() if i["state"] == "open"]

    def search_issues(self, query, state="open"):
        words = query.lower().split()
        return [i for i in self.list_issues(state) if all(w in i["title"].lower() for w in words)]

    def search_raw(self, query, state="open", fields="number,title"):
        keys = [k.strip() for k in fields.split(",")]
        return [{k: i.get(k) for k in keys} for i in self.search_issues(query, state)]

    def search_regex(self, pattern, state="open", fields="number,title"):
        keys = [k.strip() for k in fields.split(",") if k.strip()]
        return [{k: i.get(k) for k in keys}
                for i in self.list_issues(state) if matches(i, pattern)]

    def get_issue(self, n):
        issue = self.issues.get(int(n))
        return dict(issue, labels=list(issue["labels"]), assignees=list(issue["assignees"])) if issue else None

    def set_body(self, n, body, dry):
        if not dry:
            self.issues[int(n)]["body"] = body

    def close_issue(self, n, reason, dry):
        if dry:
            return
        STATES[reason]
        self.issues[int(n)]["state"] = "closed"

    def reopen_issue(self, n, dry):
        if not dry:
            self.issues[int(n)]["state"] = "open"

    def label_names(self):
        return list(self.labels)

    def ensure_label(self, name, color, desc, dry):
        if not dry and name not in self.labels:
            self.labels.append(name)

    def delete_label(self, name, dry):
        if dry:
            return
        self.labels = [l for l in self.labels if l != name]
        for issue in self.issues.values():
            issue["labels"] = [l for l in issue["labels"] if l != name]

    def add_label(self, n, label, dry):
        if dry or label in self.drop_labels:
            return
        if label not in self.issues[int(n)]["labels"]:
            self.issues[int(n)]["labels"].append(label)

    def remove_label(self, n, label, dry):
        if not dry:
            self.issues[int(n)]["labels"] = [l for l in self.issues[int(n)]["labels"] if l != label]

    def edit_labels(self, n, add, remove, dry):
        if dry:
            return None
        labels = [l for l in self.issues[int(n)]["labels"] if l not in remove]
        for name in add:
            if name not in labels:
                labels.append(name)
        self.issues[int(n)]["labels"] = labels
        return None

    def add_assignee(self, n, login, dry):
        if not dry and login not in self.issues[int(n)]["assignees"]:
            self.issues[int(n)]["assignees"].append(login)

    def remove_assignee(self, n, login, dry):
        if not dry:
            self.issues[int(n)]["assignees"] = [a for a in self.issues[int(n)]["assignees"] if a != login]

    def link_dependency(self, n, blocking, dry):
        """Write one blocked-by edge. A repeat keeps a single edge."""
        if dry:
            return
        edges = self.dependencies.setdefault(int(n), [])
        if int(blocking) not in edges:
            edges.append(int(blocking))

    def linked_blockers(self, n):
        return list(self.dependencies.get(int(n), []))

    def link_parent(self, n, parent, dry):
        """Write one parent edge. A repeat keeps a single child.

        A child already under another parent stays where it is. Moving a
        slice between epics is not this method's job.
        """
        if dry:
            return
        if any(int(n) in kids for kids in self.children.values()):
            return
        kids = self.children.setdefault(int(parent), [])
        if int(n) not in kids:
            kids.append(int(n))

    def linked_children(self, parent):
        return list(self.children.get(int(parent), []))

    def linked_parent(self, n):
        """The issue that holds `n` as a child, or zero when it has none."""
        for parent, kids in self.children.items():
            if int(n) in kids:
                return int(parent)
        return 0

    def post_comment(self, n, body, dry):
        if dry:
            return
        self.next_comment += 1
        self.issues[int(n)].setdefault("comments", []).append(
            {"id": self.next_comment, "body": body, "user": "chew-test"})

    def list_comments(self, n):
        return [dict(c) for c in self.issues[int(n)].get("comments", [])]

    def comment_bodies(self, n):
        return [c["body"] for c in self.issues[int(n)].get("comments", [])]

    def update_comment(self, cid, body, dry):
        if dry:
            return
        for issue in self.issues.values():
            for comment in issue.get("comments", []):
                if comment["id"] == cid:
                    comment["body"] = body

    def get_comment_body(self, cid):
        for issue in self.issues.values():
            for comment in issue.get("comments", []):
                if comment["id"] == cid:
                    return comment["body"]
        return None

    def login(self):
        return "chew-test"

    def is_bot_login(self, login):
        return bool(login) and str(login).endswith("[bot]")

    def pr_view(self, n):
        return self.prs.get(int(n))

    def pr_checks(self, n):
        return self.checks.get(int(n))

    def default_branch(self):
        return "main"
