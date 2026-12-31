---
description: Print the spec-to-issue published report.
values:
  spec_path:
    description: Spec file path
  issue_url:
    description: Issue URL
  route:
    description: Queue route
  triage_marker:
    description: Triage marker status
  close_out:
    description: Close-out line
  work_queue_version:
    description: work-queue version
---

## Spec published
- spec: {{spec_path}}
- issue URL: {{issue_url}}
- route: {{route}}
- triage marker: {{triage_marker}}
- close-out: {{close_out}}
- next: human approval with work-queue approve-spec, then writing-plans
- work-queue: {{work_queue_version}}
