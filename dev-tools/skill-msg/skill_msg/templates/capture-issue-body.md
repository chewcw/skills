---
description: Draft a capture issue body.
values:
  observation:
    description: The observation
  where:
    description: Plan task or skill step
  command:
    description: Command run
  output:
    description: Command output, or none
  why_not_now:
    description: What the finding interrupts
---

## What
{{observation}}

## Where seen
- Task or step: {{where}}
- Command: `{{command}}`
- Output: {{output}}

## Why not now
{{why_not_now}}
