---
description: Print the five-line threat model block.
values:
  assets:
    description: What the change can expose, corrupt, or disable
  actors:
    description: Who can reach it
  boundaries:
    description: Where trust changes
  entrypoints:
    description: Functions or routes taking untrusted input
  change_in_posture:
    description: Does it widen or narrow trust
---

## Threat model
- Assets: {{assets}}
- Actors: {{actors}}
- Boundaries: {{boundaries}}
- Entrypoints: {{entrypoints}}
- Change in posture: {{change_in_posture}}
