---
description: Print a done orchestration envelope ready to send.
values:
  recipient:
    description: Destination name or handle for the message
  subject:
    description: One-line summary of the work
  outcome:
    description: What finished, in one or more lines
  evidence:
    description: Evidence for the outcome, such as a pull request link
  detail:
    description: Path to the detail report file
---

To: {{recipient}}
Subject: {{subject}}
Kind: done

{{outcome}}

Evidence: {{evidence}}
Detail: {{detail}}
