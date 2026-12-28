---
description: Print a blocked orchestration envelope ready to send.
values:
  recipient:
    description: Destination name or handle for the message
  subject:
    description: One-line summary of the work
  blocker:
    description: What blocks the work, with the exact failure or missing fact
  needed:
    description: What unblocks it and who must provide it
  detail:
    description: Path to the detail or evidence file
---

To: {{recipient}}
Subject: {{subject}}
Kind: blocked

Blocker: {{blocker}}
Needed: {{needed}}
Detail: {{detail}}
