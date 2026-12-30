---
description: Print the intent publish report.
values:
  slug:
    description: Full intent file line, or the literal `none — doc-sourced run`
    optional: true
  epic_number:
    description: Epic issue number
  epic_title:
    description: Epic title
  slices:
    description: One slice line such as #12 Name, blocked by #10 Auth. An unblocked slice line ends with blocked by nothing.
    list: true
  next_slice:
    description: Next slice name
  partial:
    description: Partial failure note
    optional: true
  source:
    description: Input source shape and origin
  fit:
    description: Fit verdict line with the three counts
---

## Split published

**Source**  
{{source}}

**Fit verdict**  
{{fit}}

**Intent file**  
{{slug}}

**Epic**  
#{{epic_number}} — {{epic_title}}

**Slices**  
- {{slices}}

**Pick up next**  
`grill-to-spec` on {{next_slice}}.

**Partial?**  
{{partial}}
