"""Org project board backend. Issues stay the source of truth.

Every issue call delegates to the GitHub issue backend. This module owns
board calls only. Queue words become board status and assignee writes here,
and nowhere else.
"""

import os
import re
import shlex
import sys

from . import artefacts, errors
from .github import GitHubTracker, graphql, run


def project_config():
    owner = os.environ.get("QUEUE_PROJECT_OWNER") or ""
    if not owner:
        errors.envfail("QUEUE_PROJECT_OWNER is not set. Project mode needs the org login.")
    raw = os.environ.get("QUEUE_PROJECT_NUMBER") or ""
    try:
        number = int(raw)
    except ValueError:
        number = 0
    if number <= 0:
        errors.envfail(
            "QUEUE_PROJECT_NUMBER is not a positive number. "
            "Project mode needs the project number."
        )
    return owner, number


def scopes_tokens(text):
    """The scope tokens of an `auth status` output, or None when there is no line.

    Real gh prints an indented bullet with each scope quoted on its own, such
    as "  - Token scopes: 'repo', 'project'". The older fake shape quoted one
    comma-joined string. Both parse here, and a token compares exact after its
    quotes and bullet punctuation come off, so read:project alone is not
    project.
    """
    for line in text.splitlines():
        cleaned = line.lstrip()
        if cleaned.startswith("-"):
            cleaned = cleaned[1:].lstrip()
        if not cleaned.startswith("Token scopes:"):
            continue
        rest = cleaned[len("Token scopes:"):]
        tokens = []
        quoted = re.findall(r"'([^']*)'|\"([^\"]*)\"", rest)
        if quoted:
            for single, double in quoted:
                for token in (single or double).split(","):
                    token = token.strip().strip("'\"")
                    if token:
                        tokens.append(token)
            return tokens
        for token in re.split(r"[,\s]+", rest.strip()):
            token = token.strip().strip("'\",-")
            if token:
                tokens.append(token)
        return tokens
    return None


def reply_project(data):
    """The projectV2 node of a GraphQL reply, or None when the reply has no data."""
    if not isinstance(data, dict) or not isinstance(data.get("data"), dict):
        return None
    org = data["data"].get("organization")
    if not isinstance(org, dict):
        return None
    project = org.get("projectV2")
    if not isinstance(project, dict):
        return None
    return project


def stage_token(label):
    if label == "agent:spec":
        return "spec"
    if label == "agent:plan":
        return "plan"
    if label == "agent:build":
        return "build"
    if label.startswith("human:"):
        return "triage"
    return ""


def option_for_stage(token, fields):
    status_field = None
    for field in fields or []:
        if (field.get("name") or "").lower() == "status":
            status_field = field
            break
    if status_field is None:
        return None
    for option in status_field.get("options") or []:
        if token in (option.get("name") or "").lower():
            return option
    return None


def field_id(fields, name):
    for field in fields or []:
        if (field.get("name") or "").lower() == name:
            return field.get("id") or ""
    return ""


def status_repair(number, label):
    """The repair for a board status write that did not land.

    A resolved spec or plan gives a rerunnable move command. When the artefact
    cannot be resolved from the indexes (a spec outside the specs dir, or an
    issue-less artefact), no path is invented: the text names the original
    move form with its required flag and asks for the original arguments, so
    the repair cannot fail its own gate on a wrong path.
    """
    repair = "work-queue move --issue " + str(number) + " --to " + label
    if label.startswith("human:"):
        return repair + ' --reason "board sync repair"'
    if label == "agent:plan":
        spec = artefacts.spec_path_for(number)
        if spec:
            return repair + " --spec " + shlex.quote(spec)
        return (
            "re-run the original move for #" + str(number) + " to agent:plan "
            "with --spec <original spec path> "
            "(add --outside-reason <reason> when that spec is outside the specs directory)"
        )
    if label == "agent:build":
        plan_dir = artefacts.plan_dir_for(number)
        if plan_dir:
            index_name = artefacts.resolved("plan_index", "00-index.md")
            plan = plan_dir.rstrip("/") + "/" + index_name
            return repair + " --plan " + shlex.quote(plan)
        return (
            "re-run the original move for #" + str(number) + " to agent:build "
            "with --plan <original plan index path>"
        )
    return repair


def claim_repair(number, stage=None):
    if stage is None:
        stage = "agent:build"
    return "work-queue claim --stage " + stage + " --issue " + str(number)


FIELDS_QUERY = """
query($owner: String!, $number: Int!) {
  organization(login: $owner) {
    projectV2(number: $number) {
      id
      fields(first: 50) {
        nodes {
          ... on ProjectV2SingleSelectField {
            id
            name
            options { id name }
          }
          ... on ProjectV2Field {
            id
            name
          }
        }
      }
    }
  }
}
"""

ITEM_QUERY = """
query($owner: String!, $number: Int!) {
  organization(login: $owner) {
    projectV2(number: $number) {
      items(first: 100) {
        nodes {
          id
          content {
            ... on Issue { number url }
            ... on PullRequest { number url }
          }
          fieldValues(first: 50) {
            nodes {
              ... on ProjectV2ItemFieldSingleSelectValue { name optionId field { ... on ProjectV2Field { name } } }
              ... on ProjectV2ItemFieldNumberValue { number field { ... on ProjectV2Field { name } } }
              ... on ProjectV2ItemFieldTextValue { text field { ... on ProjectV2Field { name } } }
            }
          }
        }
      }
    }
  }
}
"""


class GitHubProjectTracker:
    def __init__(self, inner=None):
        project_config()
        self._inner = inner or GitHubTracker()
        self._board_read_failed = False
        self._project_node_id = None

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def preflight(self):
        self._inner.preflight()
        result = run(["auth", "status"])
        text = (result.stdout or "") + (result.stderr or "")
        if "project" not in (scopes_tokens(text) or []):
            errors.envfail(
                "the gh token has no project scope. Project mode needs it. "
                "Run: gh auth login --scopes+=project"
            )

    def _graphql(self, query, variables, dry=False):
        return graphql(query, variables, dry=dry)

    def board_fields(self):
        owner, number = project_config()
        data = self._graphql(FIELDS_QUERY, {"owner": owner, "number": number})
        if data is None:
            self._board_read_failed = True
            return None
        project = reply_project(data)
        if project is None:
            self._board_read_failed = True
            return None
        self._project_node_id = project.get("id") or None
        try:
            nodes = project["fields"]["nodes"]
        except (KeyError, TypeError):
            self._board_read_failed = True
            return None
        if not isinstance(nodes, list):
            self._board_read_failed = True
            return None
        return nodes

    def _project_id(self):
        if self._project_node_id is None:
            self.board_fields()
        return self._project_node_id or ""

    def board_item(self, number, url=None):
        owner, project_number = project_config()
        # issueNumber rides along undeclared for the flat seeded shape only.
        # The real schema has no item(issueNumber:) field to declare it on.
        data = self._graphql(
            ITEM_QUERY,
            {
                "owner": owner,
                "number": project_number,
                "issueNumber": int(number),
            },
        )
        if data is None:
            self._board_read_failed = True
            return None
        if not isinstance(data, dict) or not isinstance(data.get("data"), dict):
            # A reply without a data key is a failed read, not an empty board.
            self._board_read_failed = True
            return None
        root = data["data"]
        item = None
        saw_items = False
        org = root.get("organization")
        if isinstance(org, dict):
            project = org.get("projectV2")
            if isinstance(project, dict):
                items = project.get("items")
                nodes = items.get("nodes") if isinstance(items, dict) else None
                if isinstance(nodes, list):
                    # The real shape: no matching node means no board item.
                    saw_items = True
                    item = self._match_item(nodes, number, url)
                if item is None and not saw_items:
                    item = project.get("item")
        if item is None and not saw_items:
            # The flat shape the seeded fake state uses.
            item = root.get("projectItem")
        if item is None:
            return None
        return self._item_from_reply(item)

    @staticmethod
    def _match_item(nodes, number, url):
        for node in nodes:
            if not isinstance(node, dict):
                continue
            content = node.get("content")
            if not isinstance(content, dict):
                continue
            if content.get("number") != int(number):
                continue
            if url and content.get("url") != url:
                continue
            return node
        return None

    def _item_from_reply(self, item):
        if not isinstance(item, dict):
            self._board_read_failed = True
            return None
        if "fieldValues" in item:
            return self._item_from_graphql(item)
        if "item_id" in item:
            return item
        self._board_read_failed = True
        return None

    @staticmethod
    def _item_from_graphql(item):
        out = {
            "item_id": item.get("id") or "",
            "status": None,
            "estimate": None,
            "release": None,
            "assignees": [],
        }
        field_values = item.get("fieldValues")
        nodes = []
        if isinstance(field_values, dict):
            nodes = field_values.get("nodes") or []
        elif isinstance(field_values, list):
            nodes = field_values
        for node in nodes:
            if not isinstance(node, dict):
                continue
            field = node.get("field")
            name = (field.get("name") or "").lower() if isinstance(field, dict) else ""
            if "number" in node and name in ("estimate", ""):
                out["estimate"] = node["number"]
            elif "text" in node and name in ("release", ""):
                out["release"] = node["text"]
            elif "name" in node and name in ("status", ""):
                out["status"] = node["name"]
        return out

    def list_issues(self, state="open", label=None):
        issues = self._inner.list_issues(state=state, label=label)
        if issues is None:
            return None
        for issue in issues:
            self._board_read_failed = False
            item = self.board_item(issue["number"], url=issue.get("url") or None)
            if item is None and self._board_read_failed:
                errors.envfail(
                    "could not read the project board for #" + str(issue["number"])
                    + ". Check QUEUE_PROJECT_OWNER and QUEUE_PROJECT_NUMBER."
                )
            issue["status"] = item.get("status") if item else None
            issue["estimate"] = item.get("estimate") if item else None
            issue["release"] = item.get("release") if item else None
        return issues

    def _board_failure(self, number, repair):
        errors.drift(
            "board sync failed for #" + str(number)
            + ". The issue write landed. Repair: " + repair
        )

    def _stage_of_issue(self, number):
        issue = self._inner.get_issue(number) or {}
        for name in issue.get("labels") or []:
            if stage_token(name):
                return name
        return "agent:build"

    def claim_repair_for(self, number):
        return claim_repair(number, self._stage_of_issue(number))

    def remove_repair_for(self, number):
        args = list(sys.argv[1:])
        if args and args[0] == "claim":
            # A removal inside the claim command is its lost-race cleanup.
            # Naming that command as the repair would re-add the assignee, so
            # the repair is words only and never the claim command form.
            return (
                "sync the board assignees for #" + str(number)
                + " again with the current assignees without re-adding the removed assignee"
                + " (this removal was lost-race cleanup, so do not re-run the original command)"
            )
        removing_commands = (
            "move", "release", "park", "close", "reopen", "revise-spec", "publish-spec",
        )
        if args and args[0] in removing_commands:
            # shlex.join keeps the quoting of arguments that carry spaces.
            # A raw join would drop it and change the command.
            return "work-queue " + shlex.join(args)
        # The original removing command cannot be known safely here, so the
        # repair is words: re-run that command with its original arguments.
        # The flag each path needs is named, so no broken command is emitted
        # (release needs --reason, park needs --to and --reason, and close
        # needs --reason, none of which a reconstructed command could guess).
        words = (
            "re-run the original removing command for #" + str(number)
            + " with its original arguments"
        )
        issue = self._inner.get_issue(number) or {}
        if str(issue.get("state") or "open").lower() == "closed":
            return words + " (close needs --issue and --reason)"
        for name in issue.get("labels") or []:
            if name.startswith("human:"):
                return words + " (park needs --issue, --to and --reason; move to a human label needs --reason)"
        return words + " (release needs --issue and --reason; move needs --issue and --to plus any flag its target requires)"

    def ensure_board_item(self, issue):
        number = issue["number"]
        from .github import get_issue as raw_issue

        raw = raw_issue(number) or {}
        url = raw.get("url") or issue.get("url") or None
        self._board_read_failed = False
        item = self.board_item(number, url=url)
        if item is not None:
            return item.get("item_id")
        if self._board_read_failed:
            return None
        owner, project_number = project_config()
        project_id = self._project_id()
        if not project_id:
            return None
        data = self._graphql(
            ADD_ITEM_QUERY,
            {
                "owner": owner,
                "number": project_number,
                "projectId": project_id,
                "contentId": str(raw.get("id") or ""),
                "issueNumber": int(number),
            },
        )
        if data is None:
            return None
        self._board_read_failed = False
        try:
            return data["data"]["addProjectV2ItemById"]["item"]["id"]
        except (KeyError, TypeError):
            pass
        created = self.board_item(number, url=url)
        return created.get("item_id") if created else None

    def sync_status(self, number, label):
        repair = status_repair(number, label)
        token = stage_token(label)
        fields = self.board_fields()
        option = option_for_stage(token, fields) if fields else None
        if option is None or not fields:
            self._board_failure(number, repair)
            return None
        issue = self._inner.get_issue(number) or {"number": number}
        item_id = self.ensure_board_item(issue)
        if item_id is None:
            self._board_failure(number, repair)
            return None
        field = field_id(fields, "status")
        if not field:
            self._board_failure(number, repair)
            return None
        project_id = self._project_id()
        if not project_id:
            self._board_failure(number, repair)
            return None
        owner, project_number = project_config()
        data = self._graphql(
            SET_STATUS_QUERY,
            {
                "owner": owner,
                "number": project_number,
                "projectId": project_id,
                "itemId": item_id,
                "fieldId": field,
                "optionId": option.get("id") or "",
                "issueNumber": int(number),
            },
        )
        if data is None:
            self._board_failure(number, repair)
            return None

    def sync_assignees(self, number, logins, repair=None):
        # The real ProjectV2FieldValue input has no assignees field. GitHub
        # mirrors the issue assignees onto the board item itself, and the
        # issue assignee write already landed before sync runs. So the job
        # here is only to ensure the board item exists to show them.
        if repair is None:
            repair = self.claim_repair_for(number)
        issue = self._inner.get_issue(number) or {"number": number}
        item_id = self.ensure_board_item(issue)
        if item_id is None:
            self._board_failure(number, repair)
            return None

    def add_label(self, n, label, dry):
        self._inner.add_label(n, label, dry)
        if dry:
            return
        if label not in (self.get_issue(n) or {}).get("labels", []):
            return
        if stage_token(label):
            self.sync_status(n, label)

    def remove_label(self, n, label, dry):
        self._inner.remove_label(n, label, dry)
        if dry:
            return
        if not stage_token(label):
            return
        current = (self.get_issue(n) or {}).get("labels", [])
        if label in current:
            return
        for name in ("agent:build", "agent:plan", "agent:spec"):
            if name in current:
                self.sync_status(n, name)
                return
        for name in current:
            if stage_token(name):
                self.sync_status(n, name)
                return

    def edit_labels(self, n, add, remove, dry):
        result = self._inner.edit_labels(n, add, remove, dry)
        if dry:
            return result
        current = (self.get_issue(n) or {}).get("labels", [])
        target = None
        for name in add:
            if stage_token(name) and name in current:
                target = name
                break
        if target is None and any(stage_token(name) for name in remove):
            for name in current:
                if stage_token(name):
                    target = name
                    break
        if target is not None:
            self.sync_status(n, target)
        return result

    def add_assignee(self, n, login, dry):
        self._inner.add_assignee(n, login, dry)
        if dry:
            return
        current = (self.get_issue(n) or {}).get("assignees", [])
        if login in current:
            self.sync_assignees(n, current, repair=self.claim_repair_for(n))

    def remove_assignee(self, n, login, dry):
        self._inner.remove_assignee(n, login, dry)
        if dry:
            return
        current = (self.get_issue(n) or {}).get("assignees", [])
        if login not in current:
            self.sync_assignees(n, current, repair=self.remove_repair_for(n))


ADD_ITEM_QUERY = """
mutation($projectId: ID!, $contentId: ID!) {
  addProjectV2ItemById(input: {projectId: $projectId, contentId: $contentId}) {
    item { id }
  }
}
"""

SET_STATUS_QUERY = """
mutation($projectId: ID!, $itemId: ID!, $fieldId: ID!, $optionId: String!) {
  updateProjectV2ItemFieldValue(input: {
    projectId: $projectId, itemId: $itemId, fieldId: $fieldId,
    value: {singleSelectOptionId: $optionId}
  }) {
    projectV2Item { id }
  }
}
"""

