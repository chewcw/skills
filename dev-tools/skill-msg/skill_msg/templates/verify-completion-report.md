---
description: Print the completion report contract block.
values:
  source_file:
    description: Contract source file
  criteria:
    description: Verified criteria count
  not_covered:
    description: Uncovered line, or nothing
---

## Verification
- Contract: {{source_file}}, all {{criteria}} criteria verified against tests
- Not covered: {{not_covered}}
