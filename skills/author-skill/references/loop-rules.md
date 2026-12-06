# Loop rules

The body is frozen after Step 3. This file defines exactly how far that goes.

## What is "the body"

Frozen after the draft:

- everything in `SKILL.md` below the frontmatter
- `references/`, `scripts/`, `assets/`
- `evals/evals.json` — the behavioural cases

May change during Step 5:

- the `description:` value in `SKILL.md` frontmatter
- nothing else. Not `name`, not new frontmatter fields.

Changing an eval to match the draft is the most common way to fake a pass. If an
assertion is genuinely wrong, that is a redraft — Step 2, with RED re-run — not
an edit.

## Failure handling, by gate

| Gate | Failure | Action |
|---|---|---|
| RED | no failure observed | stop; the skill is unnecessary. Report what the agent did right |
| RED | failure observed | proceed; failures become assertions and description keywords |
| GREEN | any assertion fails | stop; report the transcript and the assertion. No rewrite |
| GREEN | grader is ambiguous | treat as FAIL. "Maybe" is not a pass |
| Triggers | positives missed | add the words the user actually typed to the description |
| Triggers | near-misses fire | narrow the description to the distinguishing symptom |
| Triggers | still failing after 5 iterations | stop; report the boundary problem |
| Any | `hc` missing or not answering (checked before Step 0) | stop immediately; report. No step runs, no substitute is tried |
| Any | `hc run` will not start after one resolve-and-retry | stop immediately; report. No fallback mechanism |
| Any | a child wrote into `~/.agents/skills` | delete what it created, then continue; report it |

## The description, precisely

What belongs in it:

- the symptom words a user types, taken from the RED prompts and the failing trigger cases
- a statement of when to use it, third person

What does not:

- a summary of the workflow — agents follow the summary and skip the body
- "when appropriate", "if needed", "consider" — these reopen negotiation
- marketing. "Powerful", "comprehensive" and "robust" move no tokens in a router

Length: the harness truncates long descriptions in the roster. Keep it under
1,024 characters, which `validate_evals.py` does not check but most harnesses
silently cut.

## Isolation

The baseline is only a baseline if the child has never seen you.

- `--no-session`, every launch. No exceptions, including the grader.
- A new terminal per run. `hc read` the old one for its transcript, then leave it alone.
- Staging under `/tmp/author-<slug>/`, one subdirectory per run, holding briefs and transcripts. The skill itself is not staged there: it goes at the project root. See Step 6.
- `~/.agents/skills` snapshotted before the first run and diffed after every run.
- Children are told not to start agents — except the GREEN child, which is executing this process and has to spawn RED children of its own. You are the only one who dispatches a baseline.

## Convergence

A description that will not converge after 5 iterations is not a wording problem.
Two likely causes:

1. **The skill overlaps a neighbour.** Report the collision: which skill wins,
   on which queries, and what the user would have to say differently. Widening
   the description to beat the neighbour makes both worse.
2. **The skill should not have a description trigger.** If it only makes sense
   when a human asks for it by name, add `disable-model-invocation: true`, move
   every `should_trigger: true` case to a note, and let `run_trigger_evals.py`
   score only the near-misses. It reports the positives as not router-testable
   rather than failing them.

## Caps

| Thing | Limit | Why |
|---|---|---|
| RED prompts | 2–3 | more is slower and rarely changes the decision |
| Trigger iterations | 5 | past this it is overfitting to the eval set |
| `SKILL.md` size | 1,500 words | depth belongs in `references/` |
| Description | 1,024 characters | harness roster truncation |

## When to escalate to a human

- GREEN failed (always — by policy)
- the eval set looks wrong, not the body
- iteration cap reached
- the skill collides with a neighbour
- shipping, which means the symlink into `~/.agents/skills` and a commit
