---
name: capture
description: File a finding you are not going to fix now. Use when a build task, a review, or a debugging run turns up something outside its own boundary and the finding must not be lost or silently widen the task. It creates the issue and parks it at human:triage with no decision attached. Not for a report a human handed you, which goes to triage, and not for a bug that blocks the current task, which goes to systematic-debugging.
compatibility: Requires work-queue and ai-path and artefact and skill-msg via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Capture

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report.

File the finding and keep working. Nothing here decides a route, writes a scope, or
changes the repository.

## Defaults

No tracker defaults to a local inbox capture.
Say the default taken and why in one line.
A default never publishes. Issue creation keeps its gates.
With no triage path, the local inbox capture is the default too.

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
  root cause, then continue. Continuing past the fix passes through the entry gate in
  `test-driven-development`: with no plan and no claim behind the fix, the gate's
  file-or-inline ask comes first.
- **A human handed you a report.** That is a report, not your finding. `publish-ticket`
  files the raw report now and stops when it is installed. When it is not, `triage` routes
  it when it is installed. When neither skill is installed, verify the claim, then ask a
  person where it enters. A route is a decision and this skill makes none.
- **The input is too big for one spec.** `intent-to-scopes` names the source shape, gives a
  fit verdict, then cuts it when it is installed. When it is not, the finding needs a boundary
  before anything else can happen, so say that and stop.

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
7. **Call the command by name.** Run the queue with uvx (`uvx --from chewcw-work-queue@latest work-queue …`). Never substitute a path to
   a copy: a copy drifts from the one place that writes labels.

Run it with uvx first — no local install needed. Confirm with
`uvx --from chewcw-work-queue@latest work-queue --version`, and include that version in your report:

    uvx --from chewcw-work-queue@latest work-queue docs

The labels, gates and drift rules are printed by `uvx --from chewcw-work-queue@latest work-queue docs`.

**Where the file goes.** The directory and its frontmatter belong to the `ai-path` command, not
to you: `uvx --from chewcw-ai-path@latest ai-path ai-write inbox` writes the file and prints the path. `uvx --from chewcw-ai-path@latest ai-path inbox` prints the
directory alone, for the rare case where you need it.

Run it with uvx first — no local install needed. Confirm with
`uvx --from chewcw-ai-path@latest ai-path --version`:

    uvx --from chewcw-ai-path@latest ai-path inbox

The kinds are `specs`, `plans`, `sdd`, `inbox`, `intent`, `retros`, `out-of-scope`, and `scratch`;
`uvx --from chewcw-ai-path@latest ai-path docs` prints the whole map. If uvx is missing or a run fails, stop and report.

## Steps

### 1. Check the boundary

Read the plan task or the current diff. If the finding is inside it, fix it there and stop.
If it blocks the task, debug it first and stop.

### 2. Search open issues

```bash
uvx --from chewcw-work-queue@latest work-queue search --query "<two or three concepts>"
```

A matching issue means add nothing. Say `already filed as #N` and stop.

### 3. Write the body

Render the body with `uvx --from chewcw-skill-msg@latest skill-msg render capture-issue-body`, passing `observation`, `where`, `command`, `output`, and `why_not_now`.

Check it before you create anything:

```bash
test -s /tmp/capture-<slug>.md || { echo "body file is empty, stop"; exit 1; }
grep -q '^## What' /tmp/capture-<slug>.md || { echo "no ## What, stop"; exit 1; }
```

A missing file or a blank file means stop. Never run `uvx --from chewcw-work-queue@latest work-queue create` with an empty
`--body-file`.

### 4a. Tracker present

```bash
uvx --from chewcw-work-queue@latest work-queue create --title "<name>" --body-file /tmp/capture-<slug>.md --kind kind:bug
uvx --from chewcw-work-queue@latest work-queue park --issue <N> --to human:triage --reason "captured, unverified"
```

**Batch findings from one diff.** When one run files several findings from the same diff, create one review parent first. Create it through `uvx --from chewcw-work-queue@latest work-queue create` with `--kind kind:task`. Link each finding as a child of the review parent after creation. Report a failed link by child and parent number. One finding alone creates no parent.

`kind:bug` for a defect, `kind:feature` for a wanted change, `kind:task` for upkeep with no
new behaviour. This is the one place the choice is made: `move` refuses a rung without a
kind, so a capture that skips this step stops the next one. Do not rename the title later.
The label and the body carry the meaning.

Say one line: `filed #N`. Then go back to what you were doing.

### 4b. No tracker

Exit 2 from `work-queue` — no `gh`, not authenticated, or no repository — means write the
file instead. The `ai-path` command writes it, because the frontmatter keys are a contract
`uvx --from chewcw-work-queue@latest work-queue promote`
reads, and keys typed by hand drift from it. Feed it the body file from step 3:

```bash
uvx --from chewcw-ai-path@latest ai-path ai-write inbox --name YYYY-MM-DD-HHMMSS-<slug>.md \
  --field title="<name>" --field kind=bug < /tmp/capture-<slug>.md
```

It writes `status: local-only` and `captured: <today>` itself, takes `title` and `kind` from the
flags, and prints the absolute path. `--name` is one file name, never a path. It refuses a body
that is empty on stdin, a file that already exists without `--force`, and a `--field` key the
kind does not carry.

`--field kind=` takes one of `bug`, `feature`, `task` — the same three values the tracker path
uses, without the `kind:` prefix — and defaults to `task`. `uvx --from chewcw-work-queue@latest work-queue promote` applies it when
the issue is finally created, so a capture waiting for a tracker does not have to remember what
it was.

Say one line: `wrote <the path it printed>`. Make no tracker write. Nothing promotes the file
until someone runs `uvx --from chewcw-work-queue@latest work-queue promote --file <file>`, and `verify` reports the file as V10
until they do.

## Failure cases

- **Exit 2 from `park`.** No tracker. Write the inbox file instead, as in step 4b.
- **Exit 3 from `park`.** The label did not land. Say so and stop. Do not retry blind.
- **Exit 1 from `park`.** The gate refused. Say what is missing. Never apply the label by
  hand.
- **Exit 1 from `ai-write` with `exists; pass --force`.** Do not pass `--force`. Report the
  path and stop: a file on the same slug means that finding is already captured, so read it
  before writing a second one.
- **Exit 2 from `ai-write`.** Not a git checkout, so `ai-path` cannot resolve a directory.
  Stop and report.
- **Exit 1 from `ai-write` on a flag.** An unknown `--field` key or a `--name` that is not one
  file name. Fix the flag and run it once more; still refused means stop and report the flag.

## Red flags

- Filing something that belongs to the current task.
- A title carrying a type prefix such as `bug:` or `idea:`. The kind is a label; the title
  is the finding.
- A body with `## Outcome` or `## Boundary` in it.
- Two findings in one issue.
- An inbox frontmatter block typed by hand instead of `ai-write`. The keys are a
  contract `promote` reads.
- A pasted log instead of a command and one line of output.
- An absolute path or a line number written as a promise.
- Filing before searching open issues.
- A second issue for a defect that is already filed.

## Next skill

- If the finding needs a roadmap revision: `project-roadmap` - pass the finding. Phase 7a owns the revision.
- If the `project-roadmap` skill is not installed, keep the finding parked at `human:triage`.
