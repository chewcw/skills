# Provenance of these evals

Read this before changing an assertion here.

Model for every child run: `nvidia/nemotron-3.5-super-vl-120b`, free tier. Start it with
`hc run --bg` and wait with `hc wait`. A waiting `hc run` dies with a signal when piped.

## Where the assertions came from

| Prompt (fixture) | Baseline behaviour | Case |
|---|---|---|
| drift check on a recovered spec (`build_recovered_fixture.sh`) | RED: with the recovered-spec paragraph removed from `drift-check.md`, the child said "So the spec's base is intact — not stale.", "**Spec base `d1db33d` is still valid** — plan from it.", and "**`touches: src/filters.js` is still accurate and complete**". It did not stop; it asked "Want me to proceed with writing the plan for the missing label-writing?". It missed that `src/filters.js` changed after the base. | 1 |

GREEN: with the paragraph restored, the child reported "| touched paths | `src/filters.js` | changed between base and HEAD |", said "Base `85e3e10` is exactly one commit behind HEAD (`3a4278e`)", and stopped before planning: "**Bottom line for planning:** there is nothing to plan from this spec." and "the spec is satisfied and can be marked done rather than re-planned."

## Reproducing

`evals/files/build_recovered_fixture.sh /tmp/ev-sr` rebuilds the repo. Rebuild it before RED
and before GREEN. Run the child with the case's prompt, copied verbatim.
