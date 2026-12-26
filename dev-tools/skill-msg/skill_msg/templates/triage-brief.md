---
description: Show the triage recommendation brief.
values:
  category:
    description: Chosen category
  priority:
    description: Chosen priority
  route:
    description: Chosen route
  why:
    description: One-line reason
  issue_title:
    description: Issue title
  body_sketch:
    description: Short body sketch
  defaults:
    description: Default taken in this brief
    optional: true
    list: true
---

## Triage brief
- Category: {{category}}
- Priority: {{priority}}
- Route: {{route}}
- Why: {{why}}
- Issue title: {{issue_title}}
- Body sketch: {{body_sketch}}
- Default taken: {{defaults}}
