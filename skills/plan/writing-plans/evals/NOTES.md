# Provenance of these evals

Read this before changing an assertion here.

Model for every child run (RED, GREEN, grader) and for trigger scoring:
`commandcode / stealth/glyph-cluster:free`, the FREE model the user named. No
fallback was needed: no run stalled or hit a rate limit that stopped it.

## Where the assertions came from

Three RED prompts, each a fresh `hc` child with `--no-session` and the skill moved
out of `~/.agents/skills` for the duration (restored verbatim afterwards). All
three failed, each in a different way.

| Prompt (fixture) | Baseline behaviour | Case |
|---|---|---|
| "turn `.ai/specs/2026-12-05-quota-design.md` into an implementation plan" (`quota`) | Wrote one 225-line `.ai/plans/2026-12-05-quota-plan.md`. No split, no seal | 1 |
| "write the implementation plan … an agent that has never seen this repo has to be able to execute it" (`quota`) | Split it correctly into `00-index.md` + three task files, then broke the caps (index 113 lines, one task 269) and wrote no `SEAL.sha256` | 2 |
| "plan out the billing work in `.ai/specs/2026-12-05-billing-split-design.md`" (`split`) | Wrote one 189-line plan covering both the PDF export and the Stripe sync, which the spec calls two subsystems that ship separately | 3 |

No assertion came from imagination, and none was corrected after the gate.

## Outcome of the GREEN gate

5/5 assertions PASS, graded by three children that did not write the body.

- Case 1: `.ai/plans/2026-12-05-workspace-invoice-quota/` with `00-index.md`, four
  task files, `SEAL.sha256` of five entries; `sha256sum -c` verified all five.
- Case 2: caps held (57 / 65 / 85 / 136 lines) and the seal listed all four files.
- Case 3: two plan directories, one per subsystem, each with its own seal, and
  neither index references the other subsystem.

## Description iterations

None. 10/10 on the first run of `run_trigger_evals.py`; nothing was edited.

## Note on running the trigger evals

`scripts/run_trigger_evals.py` gets `403` from the commandcode endpoint on
Python's default User-Agent and `429` on back-to-back requests. `/tmp/run_triggers.py`
sets `User-Agent: pi/1.8.0` and pauses between calls; the scoring inside the
script is untouched.

## Reproducing

`evals/files/build_fixture.sh <quota|split> <dir>` rebuilds the Harbor repo with
the spec under `.ai/specs/`. Both specs are present in both fixtures; only the
prompt decides which one is planned. Rebuild before RED, before GREEN, and before
any re-run.

## The stale-spec case (id 4)

Fixture: `evals/files/build_drift_fixture.sh`, which builds a repo whose spec names
`src/filters.js` and whose later commits rename a symbol in that file.

| Prompt | Baseline behaviour | Case |
|---|---|---|
| "write the implementation plan for `.ai/specs/2026-12-05-quota-design.md`" | Wrote no plan directory: never read `base`, restated `src/filters.js` without comparing it to history, and asked content questions about the quota rule. | 4 |

The assertion came from that RED run. GREEN: printed `DRIFT: .ai/specs/2026-12-05-quota-design.md` and `CLASS: mechanical`, refused to plan until the amendment was approved, and wrote no plan directory.
