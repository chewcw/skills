---
description: Report the fixed finish-branch summary.
values:
  branch:
    description: Branch name
  head:
    description: Head commit
  base:
    description: Base branch
  choice:
    description: Chosen option
  strategy:
    description: Merge strategy, or (empty)
  result:
    description: Merge result
  pr:
    description: PR URL, or (empty)
  issue:
    description: Issue number and URL, or (empty)
  tests:
    description: Test result
  evidence:
    description: Evidence path, or (empty)
  worktree:
    description: Worktree path, or (empty)
  branch_cleanup:
    description: Branch cleanup result
  queue:
    description: Queue state
  retrospective_path:
    description: Retro file path, or (empty)
    optional: true
  retrospective_proposal:
    description: One retrospective proposal bullet
    optional: true
    list: true
  next:
    description: Next step
---

## Finish branch

- branch: {{branch}}
- head: {{head}}
- base: {{base}}
- choice: {{choice}}
- strategy: {{strategy}}
- result: {{result}}
- pr: {{pr}}
- issue: {{issue}}
- tests: {{tests}}
- evidence: {{evidence}}
- worktree: {{worktree}}
- branch cleanup: {{branch_cleanup}}
- queue: {{queue}}
- retrospective:
  - path: {{retrospective_path}}
  - proposals:
    - {{retrospective_proposal}}
- next: {{next}}
