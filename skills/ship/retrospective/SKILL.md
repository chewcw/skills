---
name: retrospective
description: Extract lessons after work closes and write them where the pipeline reads them. Two modes are post-incident, after a bug is fixed via systematic-debugging, and cycle retrospective, after a plan or feature completes. Produces a dated retro file in the retros directory with concrete guardrail proposals. Proposed process or spec changes become tickets only after the human approves. Use it when the user says "retro", "postmortem", "what did we learn", or when a fix just closed a BLOCKED or multi-round fix loop. Use it also when someone asks to write down the lesson, the guardrail, or the rule. Such a rule comes out of a bug class, so the next run cannot repeat it.
compatibility: Requires ai-path and artefact via uvx. Run with uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact
---

# Retrospective

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

Work that closes without a written lesson repeats itself. This skill captures
the lesson while the context is still loaded, files it where the pipeline can
read it, and stops — routing happens through `triage`, by the human.

**Running the tools.** Every command runs in uvx form.

## Entry gate

- Search the session and repo first for the subject. Sources: an incident, bug, or finished plan or feature among the finished work in this session or repo. Take one only when a single clear candidate exists.
- With a named subject or one candidate, use it with no ask. State an inferred subject in one line: `Took <input> because <evidence>. Reply <other input> to change it.` With no human, put that line in the report.
- With zero or several candidates, stop and ask: "What should I retro? Give me the incident or the finished work." Do not move on until you get it. Default: stop. Name what is missing and end the run. With several candidates, name them all.
- Do not search closed issues or merged branches for retro topics.

## Mode 1: Post-Incident

Trigger: a bug was fixed (especially after `systematic-debugging` ran a
multi-hypothesis investigation, or a fix needed 3+ rounds), or a merged change was
reverted because it was not up to par.

Requires `uvx --from chewcw-artefact@latest artefact`.

Render the skeleton with `uvx --from chewcw-artefact@latest artefact format --kind retro-incident --target file`. Fill the four blocks. Write it with `uvx --from chewcw-ai-path@latest ai-path put retros --name YYYY-MM-DD-HHMMSS-<slug>.md`, with frontmatter, then four sections, each one to three lines.
The frontmatter carries one proposals entry for the guardrail proposal.
The entry has `status: open` and `issue: 0`.
An entry for a process change carries `doc:` with the owning path instead of `issue:`.
The file frontmatter also carries `roadmap`, `release`, and `pack_ref` when the retroed work came from a pack.
Put `roadmap`, `release`, and `pack_ref` after `proposals` in the frontmatter.

- **What broke** — the observable failure and its user-visible cost.
- **Root cause** — the one sentence from Phase 3 of the investigation, plus
  the misdirections (which hypotheses cost the most time and why).
- **How it got in** — which stage missed it: no test at the behavior
  (test-driven-development gap), a plan task that described the wrong
  behavior (writing-plans gap), a review pass that had no anchor for it
  (code-review gap), or a contract line nobody could check.
- **Guardrail proposal** — the smallest change that catches this class of
  bug earlier: a test to add, a plan-task convention, a review anchor. One
  proposal. If none exists beyond "be careful", say so instead of inventing
  ceremony.

## Mode 2: Cycle Retrospective

Trigger: a plan finished (all tasks closed, branch merged) or a feature
shipped. Run once, not per task.

Gather evidence before opinions — from artifacts, not memory:

- The ledger / `progress.md`: how many fix rounds per task, and where the loop
  capped.
- The parked findings with rulings: do any park rulings contradict each
  other? A contradiction is a process defect.
- The spec and plan: which contract lines produced no code, no test, or the
  most rework.

Render the skeleton with `uvx --from chewcw-artefact@latest artefact format --kind retro-cycle --target file`. Fill the four blocks. Write it with `uvx --from chewcw-ai-path@latest ai-path put retros --name YYYY-MM-DD-HHMMSS-<slug>.md`, with four sections:

Precede the sections with frontmatter. Carry one proposals entry per proposal, in body order.
Each entry starts with `status: open`.
Zero proposals means `proposals: []` and no entries.
The file frontmatter also carries `roadmap`, `release`, and `pack_ref` when the retroed work came from a pack.

- **Went well** — stages that produced no rework. Keep them as they are.
- **Went wrong** — each friction with its evidence: "Task 3 capped at 5 fix
  rounds. The plan's Step 2 described the wrong interface."
- **Root pattern** — the common cause behind the frictions, or "none found"
  if the frictions are unrelated. One pattern maximum. Do not force one.
- **Proposals** — zero to three items, each one a change to a specific
  artifact type (a spec convention, a plan-task rule, a review anchor, a
  work-queue gate) or a ticket for real code work.

## Routing

After the lesson is filed, route it. This skill never changes process docs and never files issues itself.

- **Process changes** (conventions, gates, review anchors): propose in the
  retro file, then ask the human. On approval, the change lands by editing
  the owning skill or pipeline doc — never silently. Default: propose only. No process document is edited.
  A guardrail change waits for human approval.
  The retro file itself is written with no ask.
- **Code work** (missing tests, a refactor the pattern exposed): propose a
  ticket body. The human runs `triage` to file and route it.
- **Ticketed proposals**: link each ticketed proposal as a child of the retro parent when a filing run files it. The retro parent is one ticket per retro file. `triage` records its number under a file-level `parent:` key in the retro frontmatter and links later proposals to that same parent.
- **Proposal target**: Each entry carries `target_kind` and `target_id`. Kinds are `ticket`, `doc`, `roadmap-revision`, and `pack-version`. The id is the issue number, the owning path, the `REL-` id, or the `slug@version` pack binding.
- **Status**: Frontmatter carries each proposal status. `triage` sets `routed` after filing.
The session that lands the work sets `done`. Phase D also sets `done` or reopens on its backstop check.
- **Read path**: `intent-to-scopes` reads top level retros before a source change re-verdict.
Archived files sit in `archive/` inside the retros directory. Phase D skips them.

## Anti-Patterns

| Anti-pattern | Why it fails |
|---|---|
| A retro with no evidence, only vibes | Next cycle cannot act on "communication could be better". Every claim cites a ledger line or artifact. |
| Ten proposals | Ten proposals is a wish list nobody reads. Cap at three, ranked. |
| Assigning blame to an agent run | The unit of analysis is the artifact and the stage, never the runner. "The plan under-specified the interface", not "Task 3's subagent was bad". |
| Retro that never routes | A lesson filed but not proposed is a diary entry. Every guardrail proposal names its owner: which skill/pipeline doc, or which future ticket. |
| Retro after every small fix | Ceremony for ceremony's sake. Mode 1 is for multi-round or root-cause hunts. Mode 2 is per cycle, once. |

## See Also

- `systematic-debugging` — feeds Mode 1 its root cause
- `intent-to-scopes` — its source change re-verdict reads retro proposals
- `triage` — the human-run router for proposed tickets

## Next skill

- If a proposal is code work that needs a ticket: `triage` - pass the retro file path and the proposal entry. A human runs `triage`.
- If a proposal needs a roadmap revision, `project-roadmap` Phase 7a owns the revision. Pass the retro file. Phase 7b records shipped dispositions.
- If the `project-roadmap` skill is not installed, write the local record with roadmap, release, and pack_ref filled. Hand it to the human and stop.
