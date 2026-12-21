---
name: dual-blind-review
description: 'Blind dual adversarial review of one target: a diff, a PR, a feature, a file, an architecture change, or a config change. Two independent judges work without seeing each other''s findings. It caps at two fix-and-rejudge rounds, then one verdict. Trigger it when the user asks to start this review on a specific target. Trigger phrases include "judgment day," "dual review," "adversarial review," "blind review," and "double-blind review". Trigger it also when the user describes the same mechanism, which is two blind reviewers and only fixing what both confirm. Do not trigger it for an ordinary single-reviewer request. Do not trigger it for a question about what adversarial or dual review means. Do not trigger it for a request to recall a past run. Do not trigger it when the phrase appears in an unrelated context, such as a scheduling "judgment day" unrelated to code. For generating rival attempts at one task, use arena when installed. When it is not installed, make each attempt by hand and review the set here.'
compatibility: Requires artefact and skill-msg on PATH or via uvx. Run with uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Dual blind review

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report.

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

The skill was called `judgment-day` before this rename. The phrase still
triggers it. The protocol is unchanged.

A parallel adversarial review protocol. Two independent judges review the same
frozen target. Neither judge sees the other's work. Their findings merge into one
ledger. Only issues that both judges independently flag get fixed. The process
runs at most two fix-and-rejudge rounds, then ends in an explicit verdict.

## Why this exists

A single reviewer, human or agent, has blind spots. It tends to notice what it
was primed to look for, and it misses what it was not primed for. Two reviewers
work blind and independent. Blind means neither sees the other's output while
forming its own view. Independent means the same target and the same criteria,
with no coordination. Two such reviewers surface a wider net of issues.
Agreement between them is a much stronger signal than either one alone. This is
expensive, at roughly twice the review effort. Reserve it for moments where
that cost pays off: before you merge something significant, or when the user
asks for it. It does not replace your normal review habits.

## Activation contract

Start this protocol only when the user asks to run it now on a specific target.
The target is a diff, a PR, a set of changed files, a design doc, or a specific
feature. The user says "judgment day" or a clear equivalent, such as "dual
review," "adversarial review," "blind review," or "double-blind review". If the
user says the trigger phrase but the target is ambiguous, ask one scope question
and stop there. The ambiguous case is "judgment day on this" with several
candidate targets in view, or with no target at all. Do not guess at scope for
something this deliberate.

Two false-positive traps apply. The first is a trigger phrase in an unrelated
context, such as a "judgment day" meeting that has nothing to do with code. The
second is a reference to a past run, such as "what came out of yesterday's
judgment day". Neither one starts the protocol.

## Entry gate

- If the chat names no concrete target, stop after the one scope question and
  wait. A target is a diff, a PR, a file set, a design doc, or a feature. Do not
  search the repo for review candidates.

This protocol replaces your normal review process for that target. Do not run
an ordinary single-pass review alongside it. Do not fall back to a normal review
if this protocol stalls. If it cannot proceed, escalate (see Decision Gates).
Never downgrade quietly to something lighter.

## Hard rules

These are not stylistic preferences. Each rule closes off a way this protocol
degrades into "just review it twice" or "review it once and pretend you reviewed
it twice."

- **Freeze the target before judging.** Snapshot exactly what you review: the
  diff, the file contents, the spec. Do that before you run either judge.
  Sometimes the target changes mid-review, for example when someone keeps
  editing the file. Then the two judges review different things, and nobody
  notices. Freeze the target explicitly instead.
- **Judges must be blind to each other.** Both judges get one frozen target and
  criteria. Run this skill in the controller session. With pi-mysubagent, the
  controller runs two `subagent` calls, one per judge. A child cannot dispatch
  judges and must report blocked. Neither judge sees the other's findings,
  prompt, or existence. Use parallel runs when possible: subagents, background
  tasks, concurrent calls. With one agent at a time, run sequential. Keep the
  first output out of the second's context. Blind sequential runs satisfy this
  rule. Sequential with knowledge does not.
- **Each judge returns one complete, neutral findings report and stops.** A
  judge finds and reports issues. It does not fix them. It does not argue for
  its own importance. It does not soften findings to seem agreeable. Wait for
  both reports in full before you do anything else. Never act on a partial
  judgment or a single one.
- **Only the orchestrator merges and acts.** The two judges do not talk to each
  other, and they do not see the merged ledger. You, or whoever runs the overall
  process, are the only reader of both reports. You merge them and decide what
  happens next.
- **Only fix what both judges independently confirm as severe.** A problem both
  judges flag is corroborated, so it is worth fixing. A problem only one judge
  flags is a *suspect* finding. Log it and leave it. Two blind judges agreeing is
  the whole point. Skip that, and you pay double for a single opinion. Findings
  that either judge marks as a minor suggestion or a stylistic nitpick stay
  informational, whatever the agreement. This protocol covers things that matter
  enough to block a merge, not a style pass.
- **Ask before the first fix round.** Ask the user before you apply fixes,
  even for confirmed severe findings. The user may want a different fix, or may
  disagree that the finding is severe. Default: fix a finding both judges confirm and mark severe. Report the rest.
- **Cap it at two fix rounds and two re-judgments.** Round one works like this.
  The judges review. Confirmed findings get fixed, with the user's go-ahead. Both
  judges then re-review, but only over the frozen ledger plus the fix delta, not
  the whole target again. If issues remain, you get one more fix-and-rejudge
  round. After that, whatever is left gets escalated. This protocol may not loop
  indefinitely chasing a clean pass.
- **End in exactly one of two states.** Every run ends in either
  `JUDGMENT: APPROVED ✅` or `JUDGMENT: ESCALATED ⚠️`. There is no quiet third
  option where you stop talking about it.

## Decision gates

Work through these as they come up. Do not wait until the end to notice that one
applies.

| Situation | What to do |
|---|---|
| Target is unclear or ambiguous | Ask one scope-clarifying question, then stop. Default: stop. |
| Both judges independently confirm the same severe finding | Tell the user what was found and by whom. Ask before fixing it. |
| Only one judge reports a finding | Record it as a suspect finding in the ledger. Do not fix it unilaterally. You can mention it to the user as a lower-confidence note, but it does not go through the fix pipeline. |
| The two judges flatly contradict each other on the same point | Do not adjudicate between them yourself. Present both positions to the user and let them decide. Default: escalate. |
| A scoped re-judgment still finds the same confirmed issue after round one's fix | You may run the final fix round, under the same ask-first rule. |
| Anything is still unresolved after two fix/re-judge rounds | Stop. Emit `JUDGMENT: ESCALATED ⚠️` with the outstanding items. Do not attempt a third round. |

## Execution steps

1. **Confirm the target and freeze it.** State exactly what you review: files, diff range,
   spec version. Freeze the target with `uvx --from chewcw-artefact@latest artefact review freeze`. Treat the snapshot as fixed.
2. **Define shared review criteria once.** Both judges need the same brief. The
   brief says what to look for, such as correctness, security, or architecture,
   as relevant to this target. It also says what counts as severe and what
   counts as a suggestion. Write it once and hand it identically to both judges.
3. **Run both judges blind and in parallel.** Use sequential-but-isolated
   when your environment cannot run two agents at once (see Hard Rules). Each
   judge gets the frozen target and the shared criteria. Each judge gets nothing
   about the other judge. Each judge returns a structured findings report (see
   Judge Report Format below) and nothing more.
4. **Merge into one ledger.** Combine both reports yourself. Run
   `uvx --from chewcw-artefact@latest artefact review check-ledger` on the merged ledger. Mark each finding one of
   three ways. `confirmed` means both judges raised the same issue. `suspect`
   means one judge raised it. `contradiction` means the judges disagree on the
   point. Route each per the Decision Gates table above.
5. **Round one fix, if needed.** Ask the user before you fix. Apply only what is
   confirmed and severe. Leave suspects and suggestions alone.
6. **Scoped re-judgment.** Send both judges back over the frozen ledger plus the
   fix delta. The fix delta states what changed and why. Do not send the entire
   target again. This keeps the second pass focused on two questions. Did the
   fix work? Did it break anything? The pass does not re-litigate everything
   from zero.
7. **Round two, if still needed.** If confirmed issues remain, run one more fix
   round (ask first) and one more scoped re-judgment. This is the last one. No
   further rounds run.
8. **Emit the verdict.** Produce the Output Contract below. End in exactly one of
   the two terminal states.

## Judge report format

Each judge should return something like this. Keep it structured, so merging is
mechanical and not interpretive:

Render each judge report with `uvx --from chewcw-skill-msg@latest skill-msg render dual-blind-review-judge-report`, passing `judge`, `target`, and each `severe`, `suggestions`, or `notes` line.

## Output contract

At the end of the run, or when escalating early per a decision gate, render the verdict with `uvx --from chewcw-skill-msg@latest skill-msg render dual-blind-review-verdict`. Pass `target`, `round`, `counts`, `fixed`, `outstanding`, and `final_line` as `JUDGMENT: APPROVED ✅` or `JUDGMENT: ESCALATED ⚠️`.
