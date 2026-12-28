---
description: Print a progress orchestration envelope ready to send.
values:
  recipient:
    description: Destination name or handle for the message
  subject:
    description: One-line summary of the work
  progress:
    description: What happened or the current state
  next_step:
    description: What happens next and who does it
  detail:
    description: Path or link to the detail file
    optional: true
---

To: {{recipient}}
Subject: {{subject}}
Kind: progress

{{progress}}

Next step: {{next_step}}
Detail: {{detail}}
