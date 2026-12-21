# Plan review page

The Markdown plan stays the source of truth. The build script writes `review.html` beside `00-index.md`.
The seal covers only `NN-*.md`. The page never edits a plan file or `SEAL.sha256`.
The page shell lives in `assets/review-template.html`. The builder lives in `scripts/build_plan_review.py`.

## Build

After `uvx --from chewcw-artefact@latest artefact plan seal <plan-dir>`, run:

    python3 <skill-directory>/scripts/build_plan_review.py <plan-dir>

The script reads `00-index.md`, every `NN-*.md`, and optional `review-diagram.svg`.
It fails when `## Review` is missing or either field is empty.
It fails when `review-diagram.svg` contains a script, event attribute, external reference, or `foreignObject`.
It writes `review.html` atomically and never changes plan Markdown or the seal.

The page shows the summary, review points, and risks first.
Then it shows the task dependency diagram, optional change diagram, files table, and collapsed task cards.
The task diagram is inline SVG from `Depends on` data. A node click opens and scrolls to its task card.
The page loads no network resource. It has no server, no send action, and no approval record.
Every plan text fragment is escaped before rendering.

## Optional change diagram

Write `review-diagram.svg` beside the plan only when the structure or flow changes.
Use plain SVG shapes, text, and a `viewBox`.
Do not use scripts, event attributes, external references, or `foreignObject`.
The page embeds the diagram only after validation. It omits the section when the file is absent.

## Notes and feedback

Selecting text opens `Add note` and `Ask a question`.
A note stores the quote, source, nearby text, tag, and question.
Tags are `question`, `decision`, `risk`, and `scope`.
Notes stay in browser localStorage under a key from the plan name and source hash.
If storage fails, notes stay in memory and the page offers JSON download.
`Copy feedback` and `Copy question` produce Markdown or a chat prompt.
A question block carries the plan name, source location, quote, and question.
To apply feedback, edit the Markdown plan, run its checks, seal it, and rebuild the page.

## Plannotator gate

Plannotator is usable when all these conditions hold:

- `plannotator` is on PATH.
- `plannotator annotate --help` lists `--gate` and `--json`.
- The run is interactive and a human is present.
- `PLAN_REVIEW_PLANNOTATOR` is not `off`.

When it is usable, run `plannotator annotate "<plan-dir>" --gate --json` and wait for the JSON result.

- `approved`: continue to archive, record, move, and Execution Handoff. Show optional feedback without editing the sealed plan.
- `annotated`: run `uvx --from chewcw-artefact@latest artefact plan verify`. If direct edits broke the seal, re-read only the changed files and complete the scoped re-review. Apply the feedback, update the optional diagram if needed, run `uvx --from chewcw-artefact@latest artefact plan check`, seal, rebuild the page, and review again.
- `dismissed`: stop. Do not archive, record, move, or hand off.

A missing binary, missing flags, no human, command failure, or invalid JSON prints the `review.html` path.
That result is never approval.
Without Plannotator, print the `review.html` path and keep the current flow.
The execution handoff question stays the approval point.
