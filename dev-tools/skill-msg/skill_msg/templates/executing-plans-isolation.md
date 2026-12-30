---
description: Ask how this plan's work should be isolated.
values:
  root:
    description: Repository root
  branch:
    description: Current branch, or detached HEAD
  branch_name:
    description: New branch name
  state:
    description: Clean, or N uncommitted files
---

## Before I write any code: how should this plan's work be isolated?

Current state: {{root}} on branch `{{branch}}` ({{state}}).

- **A:** Worktree (location per `git-worktrees`, fallback `.worktrees/{{branch_name}}` if skill not found) — your current branch and working
  directory stay untouched; the code lands in a second checkout [default]
- **B:** New branch in place — `git checkout -b {{branch_name}}`; one directory, no
  second checkout, uncommitted files carry over
- **C:** Work in place on `{{branch}}` — no new branch; this is not main/master/develop

Reply A, B, or C.
