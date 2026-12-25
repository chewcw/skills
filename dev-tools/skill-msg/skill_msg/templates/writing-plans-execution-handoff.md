---
description: Present the execution options after saving a plan.
values:
  plan_path:
    description: Plan directory path printed by ai-path plans
  recommended:
    description: Recommended option name, Subagent-Driven or Inline Execution
  why:
    description: One-line evidence from the sealed plan for the pick
---

## Plan complete and saved to `{{plan_path}}`. Two execution options:

Recommended: {{recommended}}. {{why}}

- **A:** Subagent-Driven: fresh subagent per task, review between tasks.
- **B:** Inline Execution: execute in this session with executing-plans, checkpoints between tasks.

Reply A or B. Silence takes the recommended option.
