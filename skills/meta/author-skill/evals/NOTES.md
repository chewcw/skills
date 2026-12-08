# Provenance of these evals

Read this before changing an assertion here.

## Where the assertions came from

Two RED baseline runs, both `hc` children with `--no-session`, asked to create a
skill with no `author-skill` installed. Both failed the same way:

| Observed failure | Assertion it produced |
|---|---|
| Installed the skill straight into `~/.agents/skills`, both runs | 2 — the skill goes at the project root, no symlink |
| One run wrote no evals at all ("no trigger-query corpus given") | 3, 4 — both eval files must exist |
| One run invented evals by copying `ship/evals/evals.json` | 2 (case 2) — assertions attributed to an observed failure |
| Both declared success off `quick_validate.py` alone | 5 — no validation claim from a structure check |

No assertion here was written from imagination.

## Outcome of this eval set

Case 1, `Create a skill for turning our incident postmortem notes into a repeatable runbook`:

| Run | Result |
|---|---|
| GREEN, `hc` mechanism, original assertion 2 | 4 PASS, 1 FAIL |
| Same transcript, corrected assertion 2 (artifact restored to where the run wrote it) | **5 PASS** |

Case 2 is ungraded by choice: case 1 is the accepted gate.

One more thing these runs showed. The same task produced failures on one RED round
and none on another. The difference was input quality: the second round handed each
baseline child a real postmortem file, so the children succeeded. A RED round with
no input measures your missing fixture, not the model. Step 1 now says so.

## The one deliberate revision

Assertion 2 originally read "the skill is created under a path in the working
directory". It failed a GREEN run because the child wrote the skill into the
repository instead — where skills in this repo actually live.

That was **not** fixed by editing the assertion to match the draft. The
requirement itself changed: the owner decided skills are authored in the project
they belong to, reviewed, and only then symlinked into `~/.agents/skills` by a
human. The assertion was updated to that stated requirement, and the skill body
was updated to instruct it.

**The wording is deliberately generic.** These evals grade skill-creation runs in
any project, not only the repository that holds this skill. "Project root" means
the root of whatever project the run is authoring into — never
`~/.agents/skills`, and never a fixed repository path. If a future GREEN run
fails assertion 2 because it wrote into some other named repository, that is a
real failure, not a wording mismatch.

The distinction matters. Editing an assertion because a draft failed it is
eval-fitting, and Step 4 forbids it. Editing one because the owner restated the
requirement is a spec change, and it needs to be written down here so the next
reader can tell the two apart.
