---
description: Print the spec-from-issue published report.
values:
  spec_path:
    description: Spec file path
  issue_url:
    description: Issue URL
  work_queue_version:
    description: work-queue version
---

## Spec published
- spec: {{spec_path}}
- issue URL: {{issue_url}}
- next: human approval with work-queue approve-spec, then writing-plans
- work-queue: {{work_queue_version}}
