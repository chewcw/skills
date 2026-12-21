"""Org project board backend. Issues stay the source of truth.

Every issue call delegates to the GitHub issue backend. This module owns
board calls only. Queue words become board status and assignee writes here,
and nowhere else.
"""

import os
from typing import Optional

from . import errors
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


FIELDS_QUERY = """
query($owner: String!, $number: Int!, $operation: String!) {
  organization(login: $owner) {
    projectV2(number: $number) {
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
query($owner: String!, $number: Int!, $issueNumber: Int!, $operation: String!) {
  organization(login: $owner) {
    projectV2(number: $number) {
      item(issueNumber: $issueNumber) {
        id
        fieldValues(first: 50) {
          nodes {
            ... on ProjectV2ItemFieldSingleSelectValue { name optionId field { name } }
            ... on ProjectV2ItemFieldNumberValue { number field { name } }
            ... on ProjectV2ItemFieldTextValue { text field { name } }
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

    def __getattr__(self, name):
        return getattr(self._inner, name)

    def preflight(self):
        self._inner.preflight()
        result = run(["auth", "status"])
        text = (result.stdout or "") + (result.stderr or "")
        if "project" not in text:
            errors.envfail(
                "the gh token has no project scope. Project mode needs it. "
                "Run: gh auth login --scopes+=project"
            )

    def _graphql(self, query, variables, dry=False):
        return graphql(query, variables, dry=dry)

    def board_fields(self):
        owner, number = project_config()
        data = self._graphql(
            FIELDS_QUERY,
            {"owner": owner, "number": number, "operation": "fields"},
        )
        if data is None:
            self._board_read_failed = True
            return None
        try:
            nodes = data["data"]["organization"]["projectV2"]["fields"]["nodes"]
        except (KeyError, TypeError):
            self._board_read_failed = True
            return None
        return nodes

    def board_item(self, number):
        owner, project_number = project_config()
        data = self._graphql(
            ITEM_QUERY,
            {
                "owner": owner,
                "number": project_number,
                "issueNumber": int(number),
                "operation": "item",
            },
        )
        if data is None:
            self._board_read_failed = True
            return None
        try:
            item = data["data"].get("projectItem")
        except AttributeError:
            self._board_read_failed = True
            return None
        return item

    def list_issues(self, state="open", label=None):
        issues = self._inner.list_issues(state=state, label=label)
        if issues is None:
            return None
        for issue in issues:
            self._board_read_failed = False
            item = self.board_item(issue["number"])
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

    def ensure_board_item(self, issue):
        number = issue["number"]
        self._board_read_failed = False
        item = self.board_item(number)
        if item is not None:
            return item.get("item_id")
        if self._board_read_failed:
            return None
        owner, project_number = project_config()
        from .github import get_issue as raw_issue

        raw = raw_issue(number) or {}
        data = self._graphql(
            ADD_ITEM_QUERY,
            {
                "owner": owner,
                "number": project_number,
                "projectId": "PVT_" + str(project_number),
                "contentId": str(raw.get("id") or ""),
                "issueNumber": int(number),
                "operation": "addItem",
            },
        )
        if data is None:
            return None
        self._board_read_failed = False
        created = self.board_item(number)
        return created.get("item_id") if created else None

    def sync_status(self, number, label):
        repair = "work-queue move --issue " + str(number) + " --to " + label
        token = stage_token(label)
        fields = self.board_fields()
        option = option_for_stage(token, fields) if fields else None
        if option is None:
            self._board_failure(number, repair)
        issue = self._inner.get_issue(number) or {"number": number}
        item_id = self.ensure_board_item(issue)
        if item_id is None:
            self._board_failure(number, repair)
        owner, project_number = project_config()
        field_id = ""
        for field in fields or []:
            if (field.get("name") or "").lower() == "status":
                field_id = field.get("id") or ""
                break
        data = self._graphql(
            SET_STATUS_QUERY,
            {
                "owner": owner,
                "number": project_number,
                "projectId": "PVT_" + str(project_number),
                "itemId": item_id,
                "fieldId": field_id,
                "optionId": option.get("id") or "",
                "issueNumber": int(number),
                "operation": "setStatus",
            },
        )
        if data is None:
            self._board_failure(number, repair)

    def sync_assignees(self, number, logins):
        stage = "agent:build"
        issue = self._inner.get_issue(number) or {}
        for name in issue.get("labels") or []:
            if stage_token(name):
                stage = name
                break
        repair = "work-queue claim --stage " + stage + " --issue " + str(number)
        item_id = self.ensure_board_item({"number": number})
        if item_id is None:
            self._board_failure(number, repair)
        owner, project_number = project_config()
        data = self._graphql(
            SET_ASSIGNEES_QUERY,
            {
                "owner": owner,
                "number": project_number,
                "projectId": "PVT_" + str(project_number),
                "itemId": item_id,
                "fieldId": "PVTF_assignees",
                "logins": list(logins),
                "issueNumber": int(number),
                "operation": "setAssignees",
            },
        )
        if data is None:
            self._board_failure(number, repair)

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

    def add_assignee(self, n, login, dry):
        self._inner.add_assignee(n, login, dry)
        if dry:
            return
        current = (self.get_issue(n) or {}).get("assignees", [])
        if login in current:
            self.sync_assignees(n, current)

    def remove_assignee(self, n, login, dry):
        self._inner.remove_assignee(n, login, dry)
        if dry:
            return
        current = (self.get_issue(n) or {}).get("assignees", [])
        if login not in current:
            self.sync_assignees(n, current)

ADD_ITEM_QUERY = """
mutation($projectId: ID!, $contentId: ID!, $issueNumber: Int!, $operation: String!) {
  addProjectV2ItemById(input: {projectId: $projectId, contentId: $contentId}) {
    item { id }
  }
}
"""

SET_STATUS_QUERY = """
mutation($projectId: ID!, $itemId: ID!, $fieldId: ID!, $optionId: String!, $issueNumber: Int!, $operation: String!) {
  updateProjectV2ItemFieldValue(input: {
    projectId: $projectId, itemId: $itemId, fieldId: $fieldId,
    value: {singleSelectOptionId: $optionId}
  }) {
    projectV2Item { id }
  }
}
"""

SET_ASSIGNEES_QUERY = """
mutation($projectId: ID!, $itemId: ID!, $fieldId: ID!, $logins: [String!]!, $issueNumber: Int!, $operation: String!) {
  updateProjectV2ItemFieldValue(input: {
    projectId: $projectId, itemId: $itemId, fieldId: $fieldId,
    value: {assignees: $logins}
  }) {
    projectV2Item { id }
  }
}
"""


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
