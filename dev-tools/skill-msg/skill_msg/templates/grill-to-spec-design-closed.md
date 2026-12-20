---
description: Print the grill-to-spec design closed report.
values:
  spec_path:
    description: Spec file path
  gate_verdict:
    description: Gate verdict line
---

## Design closed
- spec: {{spec_path}}
- gate: {{gate_verdict}}
- next: spec-to-issue, on {{spec_path}}
