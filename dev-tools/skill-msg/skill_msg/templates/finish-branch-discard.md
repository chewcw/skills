---
description: Ask for confirmation before discarding branch work.
values:
  name:
    description: Branch name
  commit_list:
    description: Commit list
  path:
    description: Worktree path
---

## This will permanently delete:
- Branch {{name}}
- All commits: {{commit_list}}
- Worktree at {{path}}

Type 'discard' to confirm.
