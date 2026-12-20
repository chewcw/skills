---
description: Print the fixed pull request body.
values:
  what:
    description: Outcome paragraph
  why:
    description: Problem and issue link
  closes:
    description: Issue reference such as #12
    optional: true
    list: true
  how:
    description: Load-bearing decisions
  tests:
    description: Exact test command and counts
  review:
    description: Review loop and finding state
  evidence:
    description: Evidence bundle summary
    optional: true
---

## What
{{what}}

## Why
{{why}}

## Closes
Closes {{closes}}

## How
{{how}}

## Tests
{{tests}}

## Review
{{review}}

## Evidence
{{evidence}}
