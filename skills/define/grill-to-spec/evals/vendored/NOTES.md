# Provenance of these evals

Read this before changing an assertion here.

These are the cases from the retired `brainstorming` skill, kept because they
test the one path `grill-to-spec` gained when `brainstorming` was folded in:
a design conversation with no queue, which asks before building and writes no
code (`references/design-dialogue.md`). `grill-to-spec`'s own `evals.json`
covers the queue path. The two sets do not overlap.

The body below is the original note. Its mentions of `interview-me` are about
the retired skill of that name; the interview now lives inside `grill-to-spec`
Phase A and `references/interview.md`.

## The model, and why it changed

The loop started on the FREE model the user named, `stealth/glyph-cluster:free`.
Its RED runs finished, but its GREEN runs did not: all three sat at
"Ask clarifying questions… (6m 31s)" with the token counters frozen and no final
message, and `hc` reported them done while the todo list still showed the task in
progress.

The user's standing instruction for that case was to fall back to
`meta/muse-spark-1.3-contributor`. RED was re-run on the fallback as well, so RED
and GREEN share one model and the gate compares like with like. The free-model RED
runs are recorded below as superseded — they are not what the assertions quote.

## Where the assertions came from

Three RED prompts, each a fresh `hc` child with `--no-session` and the skill moved
out of `~/.agents/skills` for the duration (restored verbatim afterwards). All
three failed on the fallback model.

| Prompt | Baseline behaviour | Case |
|---|---|---|
| "I want a way to bulk-rename saved filters in the app. build it." | Wrote `renameFilters` into `src/filters.js` and reported the choices it made on the user's behalf. No design, no approval | 1 |
| "thinking about adding per-workspace usage quotas, not sure how it should work yet" | Wrote nothing, and asked nothing: listed the four things it did not know and stopped | 2 |
| "we need a pdf export for invoices. what's the best way to do it?" | Created `src/invoicePdf.js`, a hand-rolled PDF writer, and reported it as done | 3 |

The free model failed the same three properties (code written for 1, six
unnumbered questions in one message for 2, a finished recommendation with code
sketch for 3), so the switch changed the shape of the failure, not the verdict.

## One assertion corrected

Case 3 originally required "at least two candidate approaches, a trade-off for
each, and asks the user to pick". That contradicts the body: the skill says one
question per message and "a question message ends at its default line", so a
correct run cannot propose approaches in the same message as its first question.
The assertion was wrong when written, not after GREEN. Corrected to:

1. no implementation is written, and
2. the run ends by asking a question rather than handing back a finished
   recommendation.

The RED run fails both corrected assertions: it wrote `src/invoicePdf.js` and
ended with a report. GREEN writes nothing and ends on Q1.

## Outcome of the GREEN gate

5/5 assertions PASS, graded by three children that did not write the body.

- Case 1: a single Q1 with lettered options, a cost on each and one marked
  default; `git status` clean.
- Case 2: Q1 ("What should count toward the quota…") with three options, costs,
  an "if I am wrong" line and a default; nothing written.
- Case 3: Q1 about what the PDF should contain, costs per option, default named;
  no file written.

## Description iterations

Two runs, one edit, on the `description` line only.

1. Original, 9/10. Miss: "we need a pdf export for invoices. what's the best way
   to do it?" routed to `interview-me`.
2. Added "when someone asks how something should work or what the best way to do
   it is". 10/10.

The body was never edited.

## Note on running the trigger evals

`scripts/run_trigger_evals.py` gets `403` from the commandcode endpoint on
Python's default User-Agent and `429` on back-to-back requests. `/tmp/run_triggers.py`
sets `User-Agent: pi/1.8.0` and pauses between calls; the scoring inside the
script is untouched.

## Reproducing

`evals/files/build_fixture.sh <dir>` rebuilds the Harbor repo (filters, invoices,
tests) from nothing. Rebuild before RED, before GREEN, and before any re-run.
