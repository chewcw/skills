---
name: capture
description: File a finding you are not going to fix now. Use when a build task, a review, or a debugging run turns up something outside its own boundary and the finding must not be lost or silently widen the task. It creates the issue and parks it at human:triage with no decision attached. Not for a report a human handed you, which goes to triage, and not for a bug that blocks the current task, which goes to systematic-debugging.
---

# Capture

File the finding and keep working. Nothing here decides a route, writes a scope, or
changes the repository.

## Evals

- `evals/evals.json` — behavioural cases; `evals/eval_set.json` — trigger set for `run_eval.py`.

## When to use

- A build task turns up a defect outside its own boundary.
- A review finds a real problem the branch is not about.
- A debugging run turns up a second, unrelated bug.
- A test run shows unrelated breakage.

## When not to use

- **The finding is inside the current task.** Fix it. Capture is not a way to move work
  out of a plan.
- **The bug blocks the current task.** Run `systematic-debugging`.
- **A human handed you a report.** Run `triage`. That skill verifies the claim and decides
  the route.
- **The idea is product-level with no boundary.** Run `intent-to-scopes`.

## Rules

1. **One issue per finding.** Two findings, two issues.
2. **No decision.** Do not write `## Outcome`, `## Boundary`, or a route. The
   `agent:spec` gate refuses a body without one of those headings, which is how capture
   is kept out of the spec rung.
3. **No confirmation.** File it and say one line. The item lands at `human:triage`, which
   is the holding area for work no human has vetted. Nothing gets built from it before a
   person looks.
4. **Search before you file.** Look for the same defect in open issues by concept, not by
   the words in your head. A hit means close nothing and say so.
5. **Never write a label by hand.** `park` owns the label write, and it reads the label
   back.
6. **No paths as promises.** Name the task, the step, and the command. A path rots and a
   later reader will chase a line that moved.
7. **Reach the script by path.** Resolve it once per session, as
   `../work-queue/scripts/queue.sh` or `~/.agents/skills/work-queue/scripts/queue.sh`, and
   reuse that value. A bare `queue.sh` is not on `PATH`.

## Steps

### 1. Check the boundary

Read the plan task or the current diff. If the finding is inside it, fix it there and stop.
If it blocks the task, run `systematic-debugging` and stop.

### 2. Search open issues

```bash
gh issue list --state open --search "<two or three concepts>" --json number,title
```

A matching issue means add nothing. Say `already filed as #N` and stop.

### 3. Write the body

Write to `/tmp/capture-<slug>.md`. Three headings, no more.

```markdown
## What
<the observation, one or two lines>

## Where seen
- Task or step: <plan task, skill step>
- Command: `<command>`
- Output: <one or two lines, or "none">

## Why not now
<one line naming what the finding interrupts>
```

Check it before you create anything:

```bash
test -s /tmp/capture-<slug>.md || { echo "body file is empty, stop"; exit 1; }
grep -q '^## What' /tmp/capture-<slug>.md || { echo "no ## What, stop"; exit 1; }
```

A missing file or a blank file means stop. Never run `gh issue create` with an empty
`--body-file`.

### 4a. Tracker present

```bash
gh issue create --title "bug: <name>" --body-file /tmp/capture-<slug>.md
$Q park --issue <N> --to human:triage --reason "captured, unverified"
```

Use `idea: <name>` when the finding is a wanted change rather than a defect. Do not rename
the title later. The label and the body carry the meaning.

Say one line: `filed #N`. Then go back to what you were doing.

### 4b. No tracker

Exit 2 from `queue.sh`, or `gh` reporting no repository, means write the file instead.
Use `.ai/inbox/`, or `$QUEUE_INBOX_DIR` when it is set.

```bash
mkdir -p .ai/inbox
```

Write `.ai/inbox/YYYY-MM-DD-<slug>.md` with this frontmatter above the same three
headings:

```markdown
---
status: local-only
captured: <YYYY-MM-DD>
title: bug: <name>
---
```

Say one line: `wrote .ai/inbox/<file>`. Make no tracker write. Nothing promotes the file
until someone runs `queue.sh promote --file <file>`, and `verify` reports the file as V10
until they do.

## Failure cases

- **Exit 2 from `park`.** No tracker. Write the inbox file instead, as in step 4b.
- **Exit 3 from `park`.** The label did not land. Say so and stop. Do not retry blind.
- **Exit 1 from `park`.** The gate refused. Say what is missing. Never apply the label by
  hand.

## Red flags

- Filing something that belongs to the current task.
- A body with `## Outcome` or `## Boundary` in it.
- Two findings in one issue.
- A pasted log instead of a command and one line of output.
- An absolute path or a line number written as a promise.
- Filing before searching open issues.
- A second issue for a defect that is already filed.
