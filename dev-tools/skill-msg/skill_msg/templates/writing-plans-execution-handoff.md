---
description: Present the execution options after saving a plan.
values:
  plan_path:
    description: Plan directory path printed by ai-path plans
  recommended:
    description: Recommended option name, Subagent-Driven or Inline Execution
  why:
    description: One-line evidence from the sealed plan for the pick
  a_default:
    description: "[default]" with a leading space when option A is the pick, blank otherwise
    allow_blank: true
  b_default:
    description: "[default]" with a leading space when option B is the pick, blank otherwise
    allow_blank: true
  isolation_block:
    description: Isolation section text starting with a blank line, blank when isolation was not asked
    allow_blank: true
  iso_reply_line:
    description: Reply line for the execution choice alone or for both choices
---

## Plan complete and saved to `{{plan_path}}`. Two execution options:

Recommended: {{recommended}}. {{why}}

- **A:** Subagent-Driven: fresh subagent per task, review between tasks.{{a_default}}
- **B:** Inline Execution: execute in this session with executing-plans, checkpoints between tasks.{{b_default}}
{{isolation_block}}
{{iso_reply_line}}
