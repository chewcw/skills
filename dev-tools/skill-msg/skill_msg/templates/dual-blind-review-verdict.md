---
description: Print the dual-blind-review output contract.
values:
  target:
    description: Target identity
  round:
    description: Round reached, 1 or 2
  counts:
    description: Finding counts
  fixed:
    description: What was fixed
  outstanding:
    description: Outstanding items, or (empty)
  final_line:
    description: JUDGMENT approved or escalated line
---

## Verdict
- **Target identity** — {{target}}
- **Round reached** — {{round}}
- **Counts** — {{counts}}
- **What was fixed** — {{fixed}}
- **Outstanding items** — {{outstanding}}
- **Final line** — {{final_line}}
