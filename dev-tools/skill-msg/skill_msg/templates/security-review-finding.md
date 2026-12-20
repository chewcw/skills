---
description: Print one security-review ledger finding line.
values:
  severity:
    description: Critical, Important, or Minor
  location:
    description: file:line
  cwe:
    description: CWE number
  what:
    description: The defect
  why_reachable:
    description: Why it is reachable
---

{{severity}}, {{location}}, CWE-{{cwe}}, {{what}}, {{why_reachable}}
