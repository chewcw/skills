---
name: capture
description: File a finding you are not going to fix now. Use when a build task, a review, or a debugging run turns up something outside its own boundary and the finding must not be lost or silently widen the task. It creates the issue and parks it at human:triage with no decision attached. Not for a report a human handed you, which goes to triage, and not for a bug that blocks the current task, which goes to systematic-debugging.
compatibility: Requires work-queue 0.4.x and ai-path 0.2.x on PATH. Install with uv tool install chewcw-work-queue==0.4.0 && uv tool install chewcw-ai-path==0.2.1
---

# Capture

File the finding and keep working. Nothing here decides a route, writes a scope, or
changes the repository.

## When to use

- A build task turns up a defect outside its own boundary.
- A review finds a real problem the branch is not about.
- A debugging run turns up a second, unrelated bug.
- A test run shows unrelated breakage.

## When not to use

- **The finding is inside the current task.** Fix it. Capture is not a way to move work
  out of a plan.
- **The bug blocks the current task.** Debug it now. `systematic-debugging` is the skill
  for that when it is installed, and the action is the same without it: stop, find the
  root cause, then continue.
- **A human handed you a report.** That is a report, not your finding. `triage` routes it
  when it is installed. When it is not, verify the claim, then ask a person where it
  enters, because a route is a decision and this skill makes none.
- **The idea is product-level with no boundary.** `intent-to-scopes` cuts it into slices
  when it is installed. When it is not, the finding needs a boundary before anything else
  can happen, so say that and stop.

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
7. **Call the command by name.** The queue is `work-queue`, on `PATH`. Never substitute a path to
   a copy: a copy drifts from the one place that writes labels.

Install it once if the command is missing, then confirm with `work-queue --version`:

    uv tool install chewcw-work-queue==0.4.0

Where nothing can be installed, `uvx --from chewcw-work-queue==0.4.0 work-queue` runs it once —
`dev-tools/work-queue/README.md` carries both forms. The labels, gates and drift rules are printed by `work-queue docs`.

**Where the file goes.** The directory belongs to the `ai-path` command, not to you. Run it and
use what it prints:

    ai-path inbox

Install it once if the command is missing, then confirm with `ai-path --version`:

    uv tool install chewcw-ai-path==0.2.1

Where `ai-path` cannot be installed, use `.ai/inbox/` and say once that you fell back to it. The
kinds are `specs`, `plans`, `sdd`, `inbox`, `intent`, `retros`, `out-of-scope`, and `scratch`;
`ai-path docs` prints the whole map.

## Steps

### 1. Check the boundary

Read the plan task or the current diff. If the finding is inside it, fix it there and stop.
If it blocks the task, debug it first and stop.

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
gh issue create --title "<name>" --body-file /tmp/capture-<slug>.md
work-queue kind --issue <N> --to kind:bug
work-queue park --issue <N> --to human:triage --reason "captured, unverified"
```

`kind:bug` for a defect, `kind:feature` for a wanted change, `kind:task` for upkeep with no
new behaviour. This is the one place the choice is made: `move` refuses a rung without a
kind, so a capture that skips this step stops the next one. Do not rename the title later.
The label and the body carry the meaning.

Say one line: `filed #N`. Then go back to what you were doing.

### 4b. No tracker

Exit 2 from `work-queue`, or `gh` reporting no repository, means write the file instead.
Use the directory `ai-path inbox` prints.

```bash
mkdir -p "$(ai-path inbox)"
```

Write `$(ai-path inbox)/YYYY-MM-DD-<slug>.md` with this frontmatter above the same three
headings:

```markdown
---
status: local-only
captured: <YYYY-MM-DD>
title: <name>
kind: bug
---
```

`kind:` takes one of `bug`, `feature`, `task` — the same three values the tracker path uses,
without the `kind:` prefix. `work-queue promote` applies it when the issue is finally created,
so a capture waiting for a tracker does not have to remember what it was.

Say one line: `wrote $(ai-path inbox)/<file>`. Make no tracker write. Nothing promotes the file
until someone runs `work-queue promote --file <file>`, and `verify` reports the file as V10
until they do.

## Failure cases

- **Exit 2 from `park`.** No tracker. Write the inbox file instead, as in step 4b.
- **Exit 3 from `park`.** The label did not land. Say so and stop. Do not retry blind.
- **Exit 1 from `park`.** The gate refused. Say what is missing. Never apply the label by
  hand.

## Red flags

- Filing something that belongs to the current task.
- A title carrying a type prefix such as `bug:` or `idea:`. The kind is a label; the title
  is the finding.
- A body with `## Outcome` or `## Boundary` in it.
- Two findings in one issue.
- A pasted log instead of a command and one line of output.
- An absolute path or a line number written as a promise.
- Filing before searching open issues.
- A second issue for a defect that is already filed.
