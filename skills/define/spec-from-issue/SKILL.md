---
name: spec-from-issue
description: Write a spec from what the issue already carries, with no interview. Use it when an item is labeled agent:spec. Use it when you pick up spec work unattended or in an AFK run. Use it when a scope ticket or a triaged report needs to become a spec file another agent can plan from. Parks to human:triage instead of guessing when a readiness criterion cannot be answered from the material.
compatibility: Requires work-queue and ai-path and artefact and skill-msg via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Spec from an issue

Message blocks use `skill-msg render <type>` (`render <type> --help`). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report. A human-facing rendered block is chat text to print in the reply.

## Defaults

Every question names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

The AFK half of the spec rung. `grill-to-spec` interviews a human. This skill reads the ticket. Same spec format, same readiness gate, different input.

Nobody answers by default. The design constraint: **cite it or park it.**

## Entry gate

- If the chat has no issue number and no scope ticket / triaged report pasted, stop and ask: "Which issue should I spec? Give me the issue number." Do not move on until you get it. Default: stop. Name what is missing and end the run.
- Do not search the tracker for `agent:spec` items to pick one.

## Read first

| File | For |
|---|---|
| `references/spec-format.md` | the file, the frontmatter, the template |
| `references/gate.md` | the readiness lines and the citation rule |


Confirm with
`uvx --from chewcw-work-queue@latest work-queue --version`, and print that version in
your report:

    uvx --from chewcw-work-queue@latest work-queue docs

**Where the file goes.** The directory belongs to the `ai-path` command, not you. Run it and
use what it prints:

    uvx --from chewcw-ai-path@latest ai-path specs

Confirm with `uvx --from chewcw-ai-path@latest ai-path --version`. The kinds are
`specs`, `plans`, `sdd`, `inbox`, `intent`, `retros`, `out-of-scope`, and `scratch`.
`uvx --from chewcw-ai-path@latest ai-path docs` prints the map.

## Steps

1. **Scan for a rejected draft, then claim the issue.**

   Before any claim, scan for a rejected draft.
   Find a spec file that names this issue.
   Look in `uvx --from chewcw-ai-path@latest ai-path specs` and the issue thread.
   Read the `gate:` line first.
   If the `gate:` line starts `failed — rejected by human:`, report the spec path and stop.
   Make no claim in this case. Name the revise entry in `grill-to-spec`.
   A human runs that entry. This scan comes before *Re-entering a draft*.

   ```bash
   uvx --from chewcw-work-queue@latest work-queue claim --stage agent:spec --issue <n>
   ```

   Exit 1 means another runner holds it. Stop. Do not work it.

2. **Recover the material.** Whichever is present:
   - **Scope ticket** — `## Outcome`, `## Boundary`, `## Depends on`, plus the intent file it links.
   - **Triaged report** — the `<!-- triage: … -->` comment and the original body. The triage comment is the settled part. The report is context.
   - **An existing spec file** naming this issue, in `uvx --from chewcw-ai-path@latest ai-path specs` or in the thread. Read its `status:` and `gate:` before the body:
     - `status: ready` with `gate: passed`, or with no `gate:` (a spec written before the field existed) — the rung is done. Report the path and stop.
     If the material says a human rejected this spec, name the revise entry in `grill-to-spec`.
     A human runs that entry. Do not re-interview or publish.
     - anything else — a draft or a failed run. Input, not a settled spec. Go to *Re-entering a draft* before anything else.

   Nothing usable in any of these is a V9 finding, not a prompt to invent: park it.

3. **Ground it in the repo.** Read the code the spec touches. Resolve real seams, test commands and patterns. The template omits paths, but *Seams* and *Testing Decisions* need real names. Read the ADRs in the directory `uvx --from chewcw-ai-path@latest ai-path decisions` prints touching this work. Ticket material can support a draft ADR with status Proposed through the `documentation-and-adrs` skill. This skill cannot accept an ADR. If that skill is not installed, write an ADR needed line in the spec. If a gate line needs an Accepted ADR, the line fails and the park reason names the ADR id or its absence.

   Read the project glossary with `uvx --from chewcw-ai-path@latest ai-path get glossary --name GLOSSARY.md`. Use its terms in the spec. Report any new term you name. If the glossary skill is not installed, read `docs/glossary/GLOSSARY.md` and continue. Do not write the glossary.

4. **Write the spec.** Render the skeleton with `uvx --from chewcw-artefact@latest artefact format --kind spec --target file`, fill it, and write it to `/tmp/<topic>-design.md`. Set frontmatter `topic`, `status: draft`, `issue: <n>`, `repo: <owner/name>`, `intent: <slug>@<rev>` when an intent exists. `ready` is not written here: the gate writes it. Store it only after the gate verdict. Run `uvx --from chewcw-artefact@latest artefact format --kind spec --write /tmp/<topic>-design.md` on the draft before the gate verdict.

5. **Self-review.** Placeholders, contradictions, scope too wide for one plan, anything a stranger could read two ways.

6. **Run the gate with citations.** For each line in references/gate.md, write down the source answering it. Two shapes only:

   ```
   ✅ no open question — triage comment: "Not a display bug, `src/export.py` writes rows[:-1]"
   ```

   ```
   ❌ scope fits one plan — nothing in the ticket says how large this is
   ```

   A line with no citation is a failed line. Do not reason past it.

   Write the verdict into the file. When every line passes, write `gate: passed` and `status: ready`. When any line misses, write `gate: failed — <line>: <what is missing>` and `status: needs-triage`.

   The spec file exists. Store it, and keep the ref the store prints:

   ```bash
   spec=$(uvx --from chewcw-ai-path@latest ai-path put specs --name YYYY-MM-DD-HHMMSS-<topic>-design.md < /tmp/<topic>-design.md)
   ```

   `put` refuses a stored name, which a second run hits. Pass `--force`,
   so the stored spec is the one this run built. Name it in the claim:

   ```bash
   uvx --from chewcw-work-queue@latest work-queue record --issue <n> --artefact "$spec"
   ```

   `$spec` lives for one shell. Keep the run in one shell, or write the ref into the scratch dir.

7. **Publish and route**, only with `gate: passed` and `status: ready` on disk.

   ```bash
   uvx --from chewcw-work-queue@latest work-queue publish-spec --spec "$spec" --topic <topic> --issue <n>
   ```

   `publish-spec` records `issue:` and `spec_in:`, fills labels, posts the triage marker, moves to `agent:plan`, appends the close-out line, and prints the report. Render the report in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render spec-from-issue-report`, passing `spec_path`, `issue_url` from `uvx --from chewcw-work-queue@latest work-queue url --issue <n>`, and `work_queue_version` from `uvx --from chewcw-work-queue@latest work-queue --version`. Next skill: `writing-plans`.

   The claimed issue priority label is the source for the move to `agent:plan`. A missing priority refusal happens before publication. The unattended run parks the issue at `human:triage` with reason `priority undecided`. The run publishes no new agent-rung issue in that case.

## Re-entering a draft

The most likely input on a second run is a draft the first run left behind. A parked issue comes back, and so does an interrupted run. The file's `gate:` line is the reason it stopped, the first thing this run must answer.

1. **The body is the previous run's best work, not a settled spec.** Read it and reuse it. Treat none of it as evidence a gate line passes. Only the material is evidence.
2. **Answer the recorded line first.** The triage comment returning the issue has to answer *that* line, not a neighbouring one. If it does not, park with the same reason: the line did not move, and a second run does not get to lower it.
3. **Re-run every line, not only that one.** A triage round unblocking one line can break another. A new requirement can push the scope past one plan.
4. **Fix the body against the new material.** Change what the triage comment contradicts. Leave what it confirms. Do not rewrite settled sections to look busy.
5. **Write one verdict.** `gate: passed` and `status: ready` together, or `gate: failed — …` and `status: needs-triage` together. A `failed` gate under a `ready` status is refused by `uvx --from chewcw-work-queue@latest work-queue move` and by `reconcile`, and the exact pair that makes a failed draft look finished.

A restart is not a fresh spec. Re-entering a draft the material cannot support is a park with the same line, not a second attempt with a softer reading.

## When a line fails

```bash
uvx --from chewcw-work-queue@latest work-queue move --issue <n> --to human:triage \
  --reason "gate unanswered: <line> — <what is missing>"
```

Set `status: needs-triage` and `gate: failed — <line>: <what is missing>` in the frontmatter before moving, and do not publish. The label, file, and park reason agree. Then render blocks with `skill-msg render spec-from-issue-park-question`, post the decision comment, park, and report the list and resume order.
A parked decision comment lists each open decision and the resume order.
First the human comments answers. Then move to `agent:spec`. Then run this skill again.

## What this skill must not do

- **Ask a question.** If no material answers it, park it. Default: park unless the human picks the chat ask.
- **Infer a gate line from plausibility.** "It is probably small enough" is not a citation.
- **Redesign.** The scope ticket settled the boundary and the intent settled the shape. A better idea is a note in `## Further Notes` and, if it matters, a new ticket.
- **Treat a spec file's presence as proof the rung is done.** A `ready` spec that names this issue is done. Report it and move on. A `draft` or `needs-triage` spec is a failed or unfinished run. Re-enter it per *Re-entering a draft*, and never move it to `agent:plan` on the strength of its body alone.
- **Publish a failed draft.** The `<!-- spec: -->` marker is what makes an issue look specced and what `move --to agent:plan` looks for. A failed draft stays a local file that records its failing line.
- **Flip `status: ready` to get past a refusal.** If `move` refuses the file, the file is wrong. Fix the line, or park with it.
- **Work the queue with no tracker.** `claim` and `move` exit 2 when there is no `gh` or no GitHub. Write the spec, set `status: local-only`, report the path, say the rung stays put, and stop. See `uvx --from chewcw-work-queue@latest work-queue docs` → No tracker.

## Next skill

- If the gate passes and the move succeeds: `writing-plans` - pass the spec file path.
