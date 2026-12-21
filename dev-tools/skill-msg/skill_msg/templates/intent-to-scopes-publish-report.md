---
description: Print the intent publish report.
values:
  slug:
    description: Intent slug
  epic_number:
    description: Epic issue number
  epic_title:
    description: Epic title
  slices:
    description: One slice line such as #12 Name
    list: true
  next_slice:
    description: Next slice name
  partial:
    description: Partial failure note
    optional: true
---

## Intent published
**Intent file**  
`intent/{{slug}}.md` (read it with `ai-path get intent --name {{slug}}.md`)

**Epic**  
#{{epic_number}} — {{epic_title}}

**Slices**  
- {{slices}}

**Pick up next**  
`grill-to-spec` on {{next_slice}}, after loading the intent file.

**Partial?**  
{{partial}}
