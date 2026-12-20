---
description: Print one judge report block.
values:
  judge:
    description: Judge A or B
  target:
    description: Target identity
  severe:
    description: One severe finding line
    optional: true
    list: true
  suggestions:
    description: One minor or suggestion line
    optional: true
    list: true
  notes:
    description: One scope note line
    optional: true
    list: true
---

## Judge {{judge}} Findings — {{target}}

### Severe
- {{severe}}

### Suggestion / Minor
- {{suggestions}}

### Notes
- {{notes}}
