---
name: spec-to-issue
description: Turn a spec into a GitHub issue and move it to agent:plan. Use it when the user says "make that spec a ticket", "raise a ticket for this", or "publish the spec". Use it also when a spec was settled in chat and the user says "file this". It reads a settled conversation back in five lines, then writes the file and files it. Refuses a spec whose gate failed, or one not marked ready. Not for the interview itself (grill-to-spec), writing a spec from a ticket (spec-from-issue), or writing a plan (writing-plans).
compatibility: Requires work-queue and ai-path on PATH or via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path
---

# Spec to issue

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

The last step of the spec rung. `spec-from-issue` turns a ticket into a spec. `grill-to-spec` ends at a spec file. This skill gives that file a ticket. When the spec was settled in chat and no file exists, it writes the file too, after one readback and one yes.

**Announce at start:** "I'm using the spec-to-issue skill to publish this spec and move it to agent:plan."

**Running the tools.** This skill shows bare names (`work-queue …`). Run each command
with the uvx prefix — `uvx --from chewcw-work-queue@latest work-queue …` — unless the
name is already on PATH. No local install is needed first.

**Read first**

- `references/issue-publishing.md` — the marker, comment-versus-body, the byte limit, the failure cases.
- `references/spec-format.md` — the frontmatter fields this skill checks and writes.

Read the project glossary with `ai-path get glossary --name GLOSSARY.md` when you write the issue body. Use its terms for the title and body. Where neither `ai-path` nor `uvx` is available, use `docs/glossary/GLOSSARY.md` and say once that you fell back to it. If the glossary skill is not installed, read `docs/glossary/GLOSSARY.md` directly and continue. Do not write the glossary here.

## Fit check

`$ARGUMENTS` is a subject, not an order. Decide the shape before touching the queue.

| Shape | Tell | Route |
|---|---|---|
| Publish a finished spec | a spec file exists, `status: ready`, no issue | here, from step 1 |
| Republish a revision | a ready spec names an issue. The user says it is a revision | here. Publish onto that issue. Move to `agent:plan` |
| Fix an unfinished spec | a file on disk with `status: draft` or `gate: failed` | `spec-from-issue`, or `grill-to-spec` if a human is present. Say which in one line and stop |
| Settled in this chat, no file | the conversation holds the decisions | here, from step 1. Six checks, one readback, one yes, then the file and the ticket |
| Write a spec | no spec file, no issue, and nothing settled yet | `grill-to-spec`, or `spec-from-issue` for a ticket that already exists |
| Plan the work | the spec already names an issue, and the user does not say it is a revision | `writing-plans` |
| Change the spec's content | the user wants different decisions, not a ticket | back to whoever wrote it |

One line, then the work:

```
FIT: publish — <the spec file, and why it is ready>
FIT: republish — <the spec file, the issue it names, and the revision statement>
```

If the shape is not Publish, say the route in one line and stop. Do not fix a draft, and do not write a spec, from here.

## The six checks

A spec settled in chat is filed only when all six hold:

1. The goal is in the user's own words.
2. One out-of-scope item is stated.
3. What "done" looks like is stated, and a test can tell.
4. No open question survives, and no placeholder stands in for an answer.
5. The scope fits one plan.
6. Exactly one kind fits.

A miss is a loose point. Name each miss in one line, then route:

```
LOOSE: <check> — <what the chat did not settle>
ROUTE: grill-to-spec, because <n> of the six checks missed.
```

Three gate lines never apply here: the ADR line, the intent revision, and the base commit. Never send a spec back over one of those three.

## Steps

### 1. Resolve the spec, or write it from the chat

One file the user resolved, or one this skill writes from a settled chat — never a guess.

**No file, and the chat settled it.** Run the six checks. Any miss: print the loose lines and the route line, then stop. All six hold: read the settlement back and ask one question.

```
READBACK: goal: <one line> | boundary: <one line> | done-when: <one line> | kind: <bug, feature, or task>
FILE IT: <path> as kind:<kind> on agent:plan? yes, or name the loose point.
```

Wait for the yes. Then write the file, and go to step 2:

Default: the readback is accepted when all six checks pass. The publish itself still waits for a human.

- The directory is what `ai-path specs` prints. The name follows `references/spec-format.md`.
- The frontmatter records `status: ready`, `gate: passed`, `revision: 1`, `base: $(git rev-parse HEAD)`, and `touches: []` unless the chat named real files.
- The body holds the words the user already said. Add no decision of your own.

Write nothing before the yes. Ask no second question. A no that names a loose point is a miss, and it gets the `LOOSE:` lines.

- **A spec the user named wins.** A path, a file name, a topic. Read it.
- **Otherwise** use the tool's own candidate reader, so the list and the drift rule cannot disagree:

  ```bash
  work-queue verify 2>&1 | grep '^V13'
  ```

  Each line names one ready spec with no issue. One candidate: take it and say which.
  Several: list them, one line each, and ask which. Never publish one the user did not
  resolve.

  Do not re-derive the list by reading frontmatter yourself. `V13` is the same rule
  `verify` enforces, so a spec that does not appear there is not a candidate.

- **None found.** Say so in one line and stop. There is nothing to publish. The chat path above is the only case where this skill writes a spec. Otherwise the run stops.

### 2. Check it can be published

On the chat path the fields are already right, because step 1 wrote them from the six checks. The table below is the check for a file that came from somewhere else.

Read the frontmatter and stop on the first miss. Each refusal names what is missing.

| Field | Must be | If not |
|---|---|---|
| `topic:` | present | no marker is possible. Say so and stop |
| `status:` | `ready` | it is a draft: route to `spec-from-issue` and stop |
| `gate:` | `passed`, or `passed — <note>` | `gate: failed — …` is a refused spec: name the failing line and stop. A spec with no `gate:` line never ran the gate: route to `grill-to-spec` and stop |
| `issue:` | absent, `0`, or `none` | the spec already has a ticket. Report the number, and whether that issue is open. One revision exception applies. A ready spec may publish onto the issue it names when the user says it is a revision. Without that statement, this refusal stands |

A spec that already names an issue is published work, outside the revision exception. Report the number and hand off to `writing-plans`. Do not publish a second time outside that exception.

A body with no `## Problem Statement` heading is not a spec this queue can move (`move` refuses it). Say which section is missing and stop.

### 3. Look for an issue that already covers it

On the revision path, the spec names the target issue.
Skip the search in this step. Use the `--issue <n>` shape in step 6.

```bash
work-queue search --query "<topic, in words>"
```

Two outcomes:

- **An open issue covers the topic** — the spec becomes a marked comment on it, by the `--issue <n>` shape. The body is never touched: it holds the reporter's or the ticket's words.
- **Nothing covers it** — the spec becomes a new issue, by the `--new` shape.

Never create a second issue for a topic an open one already covers. When the search result is ambiguous, name the candidate issue and ask. That question is worth one turn. A duplicate issue costs a triage round.

Default: no new issue. Name the closest candidate and stop.

### 4. Decide the kind, once

The readback named the kind, so the chat path asks no kind question. The table below is for a file that arrived with no kind.

`--new` requires exactly one `kind:`. It is a claim about what the work is, so read it from the spec rather than picking the first value that fits:

| The spec is | `--kind` |
|---|---|
| fixing a defect — something is wrong today | `kind:bug` |
| changing what a user sees or can do | `kind:feature` |
| internal work with no visible behaviour change | `kind:task` |

Two of these fit equally well: ask one question with the two options and their consequence. A wrong kind is a wrong claim about the work, travelling with the issue afterwards.

An existing issue already has its kind. Do not pass `--kind` with `--issue`.

### 5. Resolve the priority source

- **Existing issue.** Read its labels:

  ```bash
  work-queue triage --issue <n>
  ```

  An existing `priority:` label is the source. Pass no `--priority` flag with `--issue`.

- **New issue at `agent:plan`.** The source is a settled value the caller already holds. With no source, ask one question for the value. Never invent `priority:normal`.

- **No source and no answer.** Publish the new issue with no agent rung. A person routes it later and sets the priority then.

### 6. Publish, dry first

```bash
# an existing issue: a marked comment, body untouched
work-queue publish-spec --spec <file> --issue <n> --dry-run

# a new issue: the spec is the body, kind and rung attached at creation
work-queue publish-spec --spec <file> --new --kind <kind> --label agent:plan --priority priority:<value> --dry-run
```

Show the one-line plan, then run the same command without `--dry-run`.

The `--priority` flag is required with `--label agent:plan`. It is refused with `--issue`.

`--topic` is read from the frontmatter, so it is only needed when the two disagree.

The command writes `issue:` and `spec_in:` into the spec's frontmatter itself. Do not hand-edit them, and do not re-run a publish that failed for a reason the file has to fix.

### 7. Record the triage decision

Read the labels and the last marker first:

Record the triage decision here, before the rung moves to agent:plan on the issue.

```bash
work-queue triage --issue <n>
```

- A `kind:` label already on the issue wins over the table in step 4. Apply a missing one:

  ```bash
  work-queue kind --issue <n> --to kind:<value>
  ```

- A `priority:` label already on the issue wins over the value read in step 5. Apply a missing one:

  ```bash
  work-queue priority --issue <n> --to priority:<value>
  ```

- With no priority value and no human present, park the issue at `human:triage` with the reason `priority undecided`, and post no marker. A gate that decides whether work proceeds defaults to no.

Post the triage record only when the last marker is `none`. `comment --marker triage` refuses a second marker. Write the body to a temp file:

```
<!-- triage: route=agent:plan | reject=- -->
Routed to agent:plan with a published spec: kind:<kind>, priority:<priority>.
> *This was generated by AI during triage.*
```

```bash
work-queue comment --issue <n> --body-file <file> --marker triage --dry-run
```

### 8. Move the rung

```bash
work-queue move --issue <n> --to agent:plan --spec <file>
```

Only after step 6 succeeded. `move` re-checks the file against the gate's rules, applies `agent:plan`, and releases any claim. It refuses a spec whose frontmatter contradicts the issue it was handed. It also refuses a spec with no published marker. A refusal here means step 6 did not really land. Read the error, fix it, and do not work around it.

One refusal needs the right fix. If the error names `spec_in` or the frontmatter shape, the file and the post disagree. Do not publish again: set `issue: <n>` and `spec_in: comment` for an existing issue, or `spec_in: body` for a new one, then re-run the same `move`.

A `move` refusal can also name a missing priority on the rung. The fix is the priority command after a human answer:

```bash
work-queue priority --issue <n> --to priority:<value>
```

Then run the same `move` again.

Publishing sets no label on an existing issue. `move` applies the rung.

### 9. Carry the close-out command

Append one line to the spec's `## Further Notes` section, with the number from step 5:

```
Issue #<n>: once the plan is sealed, run work-queue move --issue <n> --to agent:build --plan <plan dir>/00-index.md
```

The published body or comment was copied before this line existed. Do not re-run `publish-spec` to sync it, because a second marked copy is worse than a stale one. `writing-plans` reads the file, not the thread.

### 10. Report

Four lines, then the next skill:

- the spec path
- the issue number and URL
- the close-out line now in `## Further Notes`
- the triage marker posted, or the one already on the issue
- `next: writing-plans`, which reads the spec file, not the issue thread
- the output of `work-queue --version`

## When the tracker is not there

`publish-spec` and `move` exit 2 with no `gh`, no auth, no GitHub remote, or no write access.

```bash
gh auth status
```

Say which of the four is missing. Write nothing that pretends otherwise. The spec file keeps `issue: 0`, the rung stays where it is, and the file is still valid input for a later run.

## What this skill must not do

- **Write or revise a spec body, except in the chat-settled case**. There the body holds only words the user already said, and only after the yes. A missing section on a file from elsewhere is a route back to the skill that owns it.
- **Run the readiness gate.** A spec that is not `ready` is not this skill's input. The gate belongs to `grill-to-spec` and `spec-from-issue`.
- **Interview.** One readback and one yes is the whole conversation: no Phase A question, and no second question after the yes. For a spec that is already written there is nothing to ask apart from which file, which kind, and the priority value.
- **Publish a spec with `gate: failed`.** A refused draft wears no marker.
- **Edit the issue body of an existing issue.** The spec is a comment.
- **Move the rung before publishing.** `agent:plan` with no published marker is drift, and `move` refuses it.
- **Send a settled spec back because no file exists.** Writing that file is step 1's job.
- **Use `gh issue edit` or `gh issue create` directly.** The queue owns every label.

## Red flags

- Asked "which kind?" when the spec already says what the work is.
- Skipped `search` and created an issue for a topic an open one covers.
- Published a draft, or a spec whose gate failed, because the user was in a hurry.
- Hand-edited `issue:` after a publish instead of letting `publish-spec` write it.
- Moved the rung with `gh` instead of `work-queue move`.
- Passed `--kind` with `--issue`.
- Rewrote a section of the spec to make it publishable.
- Reported done without the issue number, the spec path, and the next skill.
- Posted a triage marker on an issue that already carried one.

## Next skill

- `writing-plans` - pass the spec file path. It reads the file, not the issue thread.
