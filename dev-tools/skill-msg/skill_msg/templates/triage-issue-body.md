---
description: Draft a triage scope issue body.
values:
  outcome:
    description: What done looks like
  boundary_does:
    description: The narrow thing
  boundary_does_not:
    description: The adjacent thing left out
  established_facts:
    description: Verified fact, with code path or version
    list: true
  open_points:
    description: Open point, or nothing
    list: true
  reporter_words:
    description: Reporter words, one or two lines
---

## Outcome
{{outcome}}

## Boundary
- Does: {{boundary_does}}
- Does not: {{boundary_does_not}}

## Triage Notes

**What we've established so far:**
- {{established_facts}}

**What we still need:**
- {{open_points}}

## Further Notes
{{reporter_words}}
