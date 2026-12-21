---
description: Present the proposed slice set before gate B.
values:
  slice_1_name:
    description: First slice name
  slice_1_outcome:
    description: First slice outcome
  slice_1_does_not:
    description: First slice does not
  slice_2_name:
    description: Second slice name
  slice_2_outcome:
    description: Second slice outcome
  slice_2_does_not:
    description: Second slice does not
  slice_2_blocked_by:
    description: Second slice blocker
  fog_count:
    description: Number of fog areas
  out_of_scope:
    description: What the intent rules out
---

## Slices, in order. Risk first, not ease.

### 1. {{slice_1_name}}

**Outcome**
{{slice_1_outcome}}

**Does not do**
{{slice_1_does_not}}

**Blocked by**
nothing

### 2. {{slice_2_name}}

**Outcome**
{{slice_2_outcome}}

**Does not do**
{{slice_2_does_not}}

**Blocked by**
{{slice_2_blocked_by}}

### Kept out of the slice set

**Fog**  
{{fog_count}} areas, listed in the intent file, not ticketed yet.

**Out of scope**  
{{out_of_scope}}

Cut it or keep it? (yes / change)
