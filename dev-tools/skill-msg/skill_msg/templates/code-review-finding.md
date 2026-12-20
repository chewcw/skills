---
description: Print one code-review ledger finding line.
values:
  severity:
    description: Critical, Important, or Minor
  location:
    description: file:line
  what:
    description: The defect
  why:
    description: Why it matters
---

{{severity}}, {{location}}, {{what}}, {{why}}
