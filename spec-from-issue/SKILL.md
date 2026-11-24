---
name: spec-from-issue
description: Write a spec from what the issue already carries, with no interview. Use when an item is labeled agent:spec, when picking up spec work unattended or in an AFK run, or when a scope ticket or triaged report needs to become a spec file another agent can plan from. Parks to human:triage instead of guessing when a readiness criterion cannot be answered from the material.
---

# Spec from an issue

The AFK half of the spec rung. `grill-to-spec` interviews a human; this skill reads the ticket. Same spec format, same readiness gate, different input.

Nobody is available to answer a question here. That is the whole design constraint: **cite it or park it.**

## Read first

| File | For |
|---|---|
| `../grill-to-spec/references/spec-format.md` | the file, the frontmatter, the template |
| `../grill-to-spec/references/gate.md` | the readiness lines and the citation rule |
| `../work-queue/references/pipeline.md` | the labels and the rung's edge |

## Steps

1. **Claim the issue.**

   ```bash
   ../work-queue/scripts/queue.sh claim --stage agent:spec --issue <n>
   ```

   Exit 1 means another runner holds it. Stop; do not work it anyway.

2. **Recover the material.** Whichever is present:
   - **Scope ticket** — `## Outcome`, `## Boundary`, `## Depends on`, plus the intent file it links.
   - **Triaged report** — the `<!-- triage: … -->` comment and the original body. The triage comment is the settled part; the report is context.
   - **An existing draft spec** in the thread or in `.ai/specs/`. Use it; do not rewrite what is already settled.

   Nothing usable in any of these is a V9 finding, not a prompt to invent: park it.

3. **Ground it in the repo.** Read the code the spec touches. Resolve real seams, test commands and existing patterns. The template omits paths on purpose, but *Seams* and *Testing Decisions* need real names.

4. **Write the spec** per `spec-format.md`. Set frontmatter `topic`, `status: ready`, `issue: <n>`, `repo: <owner/name>`, `intent: <slug>@<rev>` when an intent exists.

5. **Self-review.** Placeholders, contradictions, scope too wide for one plan, anything a stranger could read two ways.

6. **Run the gate with citations.** For each line in `gate.md`, write down the source that answers it. Two shapes only:

   ```
   ✅ user stories testable — ticket `## Outcome`: "…", and the triage comment's acceptance list
   ```

   ```
   ❌ scope fits one plan — nothing in the ticket says how large this is
   ```

   A line with no citation is a failed line. Do not reason your way to a pass: the point of the citation is that a second reader can check it.

7. **Publish and move.**

   ```bash
   ../grill-to-spec/scripts/publish_spec.sh publish --spec .ai/specs/<date>-<topic>-design.md --topic <topic> --issue <n>
   ../work-queue/scripts/queue.sh move --issue <n> --to agent:plan --spec .ai/specs/<date>-<topic>-design.md
   ```

   `move` re-checks the file rules and releases the claim. Report the spec path, the issue URL, and the next skill: `ccw-superpowers:writing-plans`.

## When a line fails

```bash
../work-queue/scripts/queue.sh move --issue <n> --to human:triage \
  --reason "gate unanswered: <line> — <what is missing>"
```

Set `status: needs-triage` in the frontmatter before moving, so the file and the label agree. Then report the failed line in one sentence and stop.

## What this skill must not do

- **Ask the user a question.** If the answer is not in the material, that is a park.
- **Infer a gate line from plausibility.** "It is probably small enough" is not a citation.
- **Redesign.** The scope ticket settled the boundary and the intent settled the shape. A better idea is a note in `## Further Notes` and, if it matters, a new ticket.
- **Publish a spec that already exists.** If a spec file names this issue, the rung is already done: report it and move on.
- **Work the queue with no tracker.** `claim` and `move` exit 2 when there is no `gh` or no GitHub. Write the spec, set `status: local-only`, report the path, say the rung stays put, and stop. See `../work-queue/references/pipeline.md` → No tracker.
