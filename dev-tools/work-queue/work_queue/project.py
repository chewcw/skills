"""Org project board backend. Issues stay the source of truth.

Every issue call delegates to the GitHub issue backend. This module owns
board calls only. Queue words become board status and assignee writes here,
and nowhere else.
"""

import os
from typing import Optional

from . import errors
from .github import GitHubTracker, graphql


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
