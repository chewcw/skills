---
name: spec-to-issue
description: Turn a spec into a GitHub issue and move it to human:approve. Use it when the user says "make that spec a ticket", "raise a ticket for this", or "publish the spec". Use it also when a spec was settled in chat and the user says "file this". When all six checks hold, it writes the file and files it with no readback question. Refuses a spec whose gate failed, or one not marked ready. Not for the interview itself (grill-to-spec), writing a spec from a ticket (spec-from-issue), or writing a plan (writing-plans).
compatibility: Requires work-queue and ai-path and artefact and skill-msg via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Spec to issue

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report. A rendered block is chat text to print in the reply.

## Defaults

Every question names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

The last step of the spec rung. `spec-from-issue` turns a ticket into a spec. `grill-to-spec` ends at a spec file. This skill gives that file a ticket. When the spec was settled in chat and no file exists, it writes the file too.

**Announce at start:** "I'm using the spec-to-issue skill to publish this spec and move it to human:approve."

**Running the tools.** Every command runs in uvx form. `uvx --from chewcw-work-queue@latest work-queue …`.

**Read first**

- `references/issue-publishing.md` — the marker, comment-versus-body, the byte limit, the failure cases.
- `references/spec-format.md` — the frontmatter fields this skill checks and writes.

Read the project glossary with `uvx --from chewcw-ai-path@latest ai-path get glossary --name GLOSSARY.md` when you write the issue body. Use its terms for the title and body. If the glossary skill is not installed, read `docs/glossary/GLOSSARY.md` directly and continue. Do not write the glossary here.

## Fit check

`$ARGUMENTS` is a subject, not an order. Decide the shape before touching the queue.

| Shape | Tell | Route |
|---|---|---|
| Publish a finished spec | a spec file exists, `status: ready`, no issue | here, from step 1 |
| Republish a revision | a ready spec names an issue. The user says it is a revision | here. Publish onto that issue. Land at `human:approve` |
| Fix an unfinished spec | a file on disk with `status: draft` or `gate: failed` | `spec-from-issue`, or `grill-to-spec` if a human is present. Say which in one line and stop |
| Settled in this chat, no file | the conversation holds the decisions | here, from step 1. Six checks, then the file and the ticket with no readback question |
| Write a spec | no spec file, no issue, and nothing settled yet | `grill-to-spec`, or `spec-from-issue` for a ticket that already exists |
| Plan the work | the spec names an issue, and the user does not say it is a revision | Approved: `writing-plans`. Unapproved: approval |
| Change the spec's content | the user wants different decisions, not a ticket | back to whoever wrote it |

One line, then the work:

```
FIT: publish — <the spec file, and why it is ready>
FIT: republish — <the spec file, the issue it names, and the revision statement>
```

If the shape is not Publish, say the route in one line and stop.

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

Three gate lines never apply here: the ADR line, the intent revision, and the base commit.

## Steps

### 1. Resolve the spec, or write it from the chat

One file the user resolved, or one this skill writes from a settled chat — never a guess.

**No file, and the chat settled it.** Run the six checks. Any miss prints loose and route lines, then stops. All six hold: write the file with no readback question, then go to step 2.
State: `Took <pick> because <reason>. Reply <other option> to change it.` With no human, put that line in the report.


- Render the skeleton with `uvx --from chewcw-artefact@latest artefact format --kind spec --target file`, then fill it. Render the issue body with `uvx --from chewcw-artefact@latest artefact format --kind spec --target issue`.
- The directory is what `uvx --from chewcw-ai-path@latest ai-path specs` prints. The name follows `references/spec-format.md`.
- The frontmatter records `status: ready`, `gate: passed`, `revision: 1`, `base: $(git rev-parse HEAD)`, and `touches: []` unless the chat named real files.
- The body holds words the user said.

- **A spec the user named wins.** A path, a file name, a topic. Read it.
- **Otherwise** use the tool's candidate reader, so the list and the drift rule cannot disagree:

  ```bash
  uvx --from chewcw-work-queue@latest work-queue verify 2>&1 | grep '^V13'
  ```

  Each line names one ready spec with no issue. One candidate: take it and say which.
  Several: list them, one line each, and ask which. Never publish one the user did not
  resolve.

  Do not re-derive the list by reading frontmatter. `V13` is the same rule
  `verify` enforces, so a missing spec is not a candidate.

- **None found.** Say so in one line and stop. Nothing to publish. The chat path above is the only case this skill writes a spec.

### 2. Check it can be published

On the chat path the fields are right, because step 1 wrote them from the six checks. The table below checks a file from elsewhere.

Read the frontmatter and stop on the first miss. Each refusal names what is missing.

| Field | Must be | If not |
|---|---|---|
| `topic:` | present | no marker is possible. Say so and stop |
| `status:` | `ready` | it is a draft: route to `spec-from-issue` and stop |
| `gate:` | `passed`, or `passed — <note>` | `gate: failed — …` is a refused spec: name the failing line and stop. A spec with no `gate:` line never ran the gate: route to `grill-to-spec` and stop |
| `issue:` | absent, `0`, or `none` | the spec has a ticket. Report the number, and whether that issue is open. One revision exception applies. A ready spec may publish onto the issue it names when the user says it is a revision. Without that statement, this refusal stands |

A spec that names an issue is published work. Report the number. Approved: `writing-plans`. Do not publish a second time, except the revision path above.

A body with no `## Problem Statement` heading or no `## Success Criteria` heading is not a spec this queue can move (`move` refuses it). Say which section is missing and stop.

### 3. Look for an issue covering it

On the revision path, the spec names the target issue.
Skip this search. Use the `--issue <n>` shape in step 6.

```bash
uvx --from chewcw-work-queue@latest work-queue search --query "<topic, in words>"
```

Two outcomes:

- **An open issue covers the topic** — the spec becomes a marked comment on it, by the `--issue <n>` shape. The body is never touched: it holds the reporter's or the ticket's words.
- **Nothing covers it** — the spec becomes a new issue, by the `--new` shape.

One clear search match takes no ask. State the took line with its evidence.

Never create a second issue for a topic an open one already covers. When several matches are ambiguous, list them for a pick and ask. One question beats a duplicate issue.

Default: no new issue and no pick. On silence, stop and wait for the pick.

### 4. Decide the kind, once

On the chat path, step 1 named the kind. The table below is for a file with no kind.

`--new` requires exactly one `kind:`. It is a claim about the work, so read it from the spec rather than the first value that fits:

| The spec is | `--kind` |
|---|---|
| fixing a defect — something is wrong today | `kind:bug` |
| changing what a user sees or can do | `kind:feature` |
| internal work with no visible behaviour change | `kind:task` |

If two fit equally, ask one question with the two options and their consequence. A wrong kind travels with the issue.

An existing issue has its kind. Do not pass `--kind` with `--issue`.

### 5. Resolve the priority source

Order: existing label, caller value, then inference from clear signals. No clear signal means `priority:normal`.

- **Existing issue.** Read its labels:

  ```bash
  uvx --from chewcw-work-queue@latest work-queue triage --issue <n>
  ```

  With a label, pass no flag.
  With no label, pass `--priority priority:<value>`.

- **New issue at `human:approve`.** Pass a caller value.
  With no source, pass `--priority priority:<value>`.

Took line: `Took priority:high because the spec names a release blocker. Reply priority:normal to change it.`

### 6. Publish and route

Route the Out of Scope lines before you publish.
Run `uvx --from chewcw-work-queue@latest work-queue record-out-of-scope --spec <file>` for every `never:` bullet.
Route each `later:` bullet through the `capture` skill, when installed.
When the `capture` skill is not installed, file it with `work-queue create` and park it at `human:triage`.
Write the captured issue number back into the bullet before you publish.
A no-tracker capture writes the inbox file instead. Write that file name back into the bullet instead.
Dry run first:

```bash
# a new issue: the spec is the body, kind and rung attached at creation
uvx --from chewcw-work-queue@latest work-queue publish-spec --spec <file> --new --kind <kind> --priority priority:<value> --dry-run
uvx --from chewcw-work-queue@latest work-queue publish-spec --spec <file> --new --kind <kind> --priority priority:<value>

# an existing issue: a marked comment, body untouched
uvx --from chewcw-work-queue@latest work-queue publish-spec --spec <file> --issue <n> --dry-run
uvx --from chewcw-work-queue@latest work-queue publish-spec --spec <file> --issue <n>
```

The command checks the spec and labels before a write. It publishes, records `issue:` and `spec_in:`, fills missing labels, and posts the triage marker `<!-- triage: route=human:approve | reject=- -->` when absent. It moves to `human:approve`, appends the close-out line, and checks the finished route.

Exit 3 names the missing step and the retry command. Run it. A rerun adopts the open same-body issue, posting no duplicates.

### 7. Report and stop

Render the report in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render spec-to-issue-report`, passing `spec_path`, `issue_url` from `uvx --from chewcw-work-queue@latest work-queue url --issue <n>`, `route`, `triage_marker`, `close_out`, and `work_queue_version` from `uvx --from chewcw-work-queue@latest work-queue --version`.

Stop here by default.
Do not start `writing-plans`, edit code, run tests, or dispatch implementers.
Wait for a separate user request.
One exception follows a recorded human approval in this session.
The approval must cover the current spec text.
Changed text ends the old approval, so stop again.
Unapproved or uncertain size also stops here.
Small means one task, one test cycle, at most four touched files, one deliverable, and one gate.
The spec must carry the basis line in Implementation Decisions.
`writing-plans` verifies size again at mapping.
If every check holds, continue here into `writing-plans`.
It claims `agent:plan`, seals one plan, and moves to `agent:build`.
Publishing still lands at `human:approve` always.
No agent exception records approval.

## When the tracker is not there

`publish-spec` and `move` exit 2 with no `gh`, no auth, no GitHub remote, or no write access.

```bash
gh auth status
```

Say which of the four is missing. Write nothing pretending otherwise. The spec file keeps `issue: 0` and stays valid input for a later run.

## What this skill must not do

- **Write or revise a spec body, except in the chat-settled case**. The body holds only words the user said. Write it only when all six checks hold. A missing section on a file from elsewhere routes back to the owning skill.
- **Interview.** No Phase A question runs here. For a chat-settled spec, no readback question runs when all six checks hold. For a spec that is written there is nothing to ask apart from which file and which kind.
- **Edit the issue body of an existing issue.** The spec is a comment.
- **Move the rung before publishing.** `human:approve` with no published marker is drift, and `move` refuses it.
- **Plan or implement in this turn.** Do not start `writing-plans`, edit code, run tests, or dispatch implementers after publishing. Step 7 allows one recorded-approval small-spec continuation.
- **Run a manual triage comment, `move`, or close-out edit after `publish-spec`.** Do not run `uvx --from chewcw-work-queue@latest work-queue comment --issue <n> --body-file <file> --marker triage --dry-run`, `uvx --from chewcw-work-queue@latest work-queue kind --issue <n> --to kind:<value>`, or `uvx --from chewcw-work-queue@latest work-queue priority --issue <n> --to priority:<value>` after it. The `### 7. Record the triage decision` step and the `priority undecided` path are folded into `publish-spec`.
- **Use `gh issue edit` or `gh issue create` directly.** The queue owns every label.

## Red flags

- Skipped `search` and created an issue for a topic an open one covers.
- Published a draft, or a spec whose gate failed, because the user was in a hurry.
- Moved the rung by hand after `publish-spec`.
- Started `writing-plans` or code in the same turn as publishing without a recorded human approval and a small basis line.
- Passed `--kind` with `--issue`.
- Rewrote a section of the spec to make it publishable.
- Reported done without issue number, spec path, and human approval as next.
- Posted a triage marker on an issue that carried one.

## Next skill

- After approval: `writing-plans`, pass the spec file path. It reads the file, not the issue thread. Do not start either in this turn unless Step 7 holds.
