---
description: Print a decision-required orchestration envelope ready to send.
values:
  recipient:
    description: Destination name or handle for the message
  subject:
    description: One-line summary of the work
  decision:
    description: The question that needs an answer
  options:
    description: One reply option per value
    list: true
  default:
    description: The option taken if no answer arrives, with its reason
  detail:
    description: Path or link to the detail file
    optional: true
---

To: {{recipient}}
Subject: {{subject}}
Kind: decision-required

{{decision}}

Options:
- {{options}}

Default: {{default}}
Detail: {{detail}}
