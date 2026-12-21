---
description: Present the execution options after saving a plan.
values:
  plan_path:
    description: Plan directory path printed by ai-path plans
---

## Plan complete and saved to `{{plan_path}}`. Two execution options:

- **A:** Subagent-Driven (recommended): fresh subagent per task, review between tasks. [default]
- **B:** Inline Execution: execute in this session with executing-plans, checkpoints between tasks.

Reply A or B. Silence takes the default.
