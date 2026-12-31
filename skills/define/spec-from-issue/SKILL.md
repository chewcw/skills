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

   Before any claim, scan for a rejected draft. Find a spec file that names this issue in `uvx --from chewcw-ai-path@latest ai-path specs` or the issue thread.
   Read the `gate:` line first. If it starts `failed — rejected by human:`, report the path and stop. Make no claim.
   Name the revise entry in `grill-to-spec`. A human runs that entry.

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

3. **Ground it in the repo.** Read the code the spec touches. Resolve real seams, test commands, and patterns. The template omits paths. *Seams* and *Testing Decisions* need real names. Read ADRs touching this work in the directory `uvx --from chewcw-ai-path@latest ai-path decisions` prints. Ticket material can support a Proposed ADR draft through `documentation-and-adrs`. This skill cannot accept an ADR. Without that skill, write an ADR needed line. A gate line that needs an Accepted ADR fails.

   Read the project glossary with `uvx --from chewcw-ai-path@latest ai-path get glossary --name GLOSSARY.md`. Use its terms in the spec. If the glossary skill is not installed, read `docs/glossary/GLOSSARY.md` and continue. Do not write the glossary.

4. **Write the spec.** Render the skeleton with `uvx --from chewcw-artefact@latest artefact format --kind spec --target file`, fill it, and write it to `/tmp/<topic>-design.md`. Set frontmatter `topic`, `status: draft`, `issue: <n>`, `repo: <owner/name>`, `intent: <slug>@<rev>` when an intent exists. Store the draft after the gate verdict. Run `uvx --from chewcw-artefact@latest artefact format --kind spec --write /tmp/<topic>-design.md` before the verdict.

5. **Self-review.** Placeholders, contradictions, scope too wide for one plan, anything a stranger could read two ways.

6. **Run the gate with citations.** For each line in references/gate.md, write down the source answering it. Two shapes only:

   ```
   ✅ no open question — triage comment: "Not a display bug, `src/export.py` writes rows[:-1]"
   ```

   ```
   ❌ scope fits one plan — nothing in the ticket says how large this is
   ```

   A line with no citation is a failed line. Do not reason past it.

   The gate also estimates task size for the fast path.
   Expand the `touches` pathspecs and count the files.
   The count must be at most four.
   Count deliverables in the user stories.
   That count must be one.
   When both counts hold, write one basis line in Implementation Decisions.
   The line reads `Task size: one task — basis: <file count>, <one deliverable>, seam <named seam>`.
   Write no basis line when the material cannot show the size.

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

   `$spec` lives for one shell. Keep one shell or write the ref in the scratch dir.

7. **Publish and route**, only with `gate: passed` and `status: ready` on disk.

   ```bash
   uvx --from chewcw-work-queue@latest work-queue publish-spec --spec "$spec" --topic <topic> --issue <n>
   ```

   `publish-spec` records `issue:` and `spec_in:`, fills labels, posts the triage marker, moves to `human:approve`, appends the close-out line, and prints the report. Render the report in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render spec-from-issue-report`, passing `spec_path`, `issue_url` from `uvx --from chewcw-work-queue@latest work-queue url --issue <n>`, and `work_queue_version` from `uvx --from chewcw-work-queue@latest work-queue --version`. Next: human approval, then writing-plans.
   Publishing still lands at `human:approve` always.
   No agent exception records approval.
   An unattended run stops at `human:approve`.
   A human here may record approval in this same session.
   A small approved spec may then continue into `writing-plans`.
   Small needs the Step 6 basis line in the current text.
   Changed text ends the old approval, so stop again.
   Uncertain size also stops the continuation.

   The claimed priority label sources the `human:approve` move. An unattended run parks at `human:triage` with reason `priority undecided`. It publishes no new agent rung issue then.

## Re-entering a draft

The most likely input on a second run is a draft the first run left behind. A parked issue comes back, and so does an interrupted run. The file's `gate:` line is the reason it stopped, the first thing this run must answer.

1. **The body is the previous run's best work, not a settled spec.** Read and reuse it. Treat none of it as gate evidence. Only the material is evidence.
2. **Answer the recorded line first.** The returning triage comment must answer *that* line. If it does not, park with the same reason. A second run does not lower the line.
3. **Re-run every line, not only that one.** A triage round unblocking one line can break another. A new requirement can push the scope past one plan.
4. **Fix the body against the new material.** Change what the triage comment contradicts. Leave what it confirms. Do not rewrite settled sections.
5. **Write one verdict.** `gate: passed` and `status: ready` together, or `gate: failed — …` and `status: needs-triage` together. `move` and `reconcile` refuse a `failed` gate under a `ready` status. That exact pair makes a failed draft look finished.

A restart is not a fresh spec.

## When a line fails

```bash
uvx --from chewcw-work-queue@latest work-queue move --issue <n> --to human:triage \
  --reason "gate unanswered: <line> — <what is missing>"
```

Set `status: needs-triage` and `gate: failed — <line>: <what is missing>` in the frontmatter before moving, and do not publish. The label, file, and park reason agree. Then render blocks with `skill-msg render spec-from-issue-park-question`, post the decision comment, park, and report the list and resume order.

When the failed line is `scope fits one plan`, the park question offers a slicing route. Option A [default] runs `intent-to-scopes` with this issue as source. It slices the work into new tickets. Option B asks the human to comment a size citation that the work fits one plan. The resume order names both paths. The first path runs `intent-to-scopes` on this issue. The second path comments the size citation. Then the human moves this issue to `agent:spec` with `work-queue move` and runs this skill again. If `intent-to-scopes` is not installed, the park keeps the generic resume order below.

A parked decision comment lists each open decision and the resume order.
First the human comments answers. Then move to `agent:spec`. Then run this skill again.

## What this skill must not do

- **Ask a question.** If no material answers it, park it. Default: park unless the human picks the chat ask.
- **Infer a gate line from plausibility.** "It is probably small enough" is not a citation.
- **Redesign.** The scope ticket settled the boundary. The intent settled the shape. A better idea is a note in `## Further Notes`. It matters only as a new ticket.
- **Work the queue with no tracker.** `claim` and `move` exit 2 with no `gh` or no GitHub. Write the spec with `status: local-only`. Report the path. Say the rung stays put. Stop. See `uvx --from chewcw-work-queue@latest work-queue docs` → No tracker.

## Next skill

- If publishing succeeds: human approval, then writing-plans. Pass the spec file path. A recorded approval plus a small basis line may continue here in this session. Otherwise stop.
