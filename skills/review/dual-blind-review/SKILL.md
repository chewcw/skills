---
name: dual-blind-review
description: Runs an explicit blind dual adversarial review on a concrete review target (a diff, a PR, a feature, a file, an architecture or config change) using two independent judges who don't see each other's findings, then applies at most two scoped fix-and-rejudge rounds before returning one final verdict. Trigger this when the user is asking to start this review right now on a specific target, using a phrase like "judgment day," "dual review," "adversarial review," "blind review," or "double-blind review" — or clearly describing the same mechanism (two blind reviewers, only fixing what both confirm) without the exact words. Don't trigger for ordinary single-reviewer requests, questions about what adversarial/dual review means, requests to recall a past dual-blind-review run, or a trigger phrase used in an unrelated context (e.g. a scheduling "judgment day" unrelated to code).
---

# Dual blind review

The skill was called `judgment-day` before this rename. The phrase still
triggers it, and the protocol is unchanged.

A parallel adversarial review protocol. Two independent judges review the same frozen target without seeing each other's work, their findings get merged into one ledger, and only issues *both* judges independently flag get fixed — capped at two fix/re-judge rounds before the process ends in an explicit verdict.

## Why this exists

A single reviewer (human or agent) has blind spots — it tends to notice what it was primed to look for and miss what it wasn't. Two reviewers who work *blind* (neither sees the other's output while forming their own) and *independently* (same target, same criteria, no coordination) surface a wider net of issues, and agreement between them is a much stronger signal than either one alone. This is expensive — it costs roughly 2x the review effort — so it's reserved for moments where that cost is worth it: before merging something significant, or when the user explicitly asks for it. It is not a replacement for your normal review habits; use it when the stakes call for it.

## Activation contract

Only start this protocol when the user is asking to run it *now* on a specific target — they say "judgment day" or a clear equivalent ("dual review," "adversarial review," "blind review," "double-blind review," etc.) **and** there's a concrete target to point it at (a diff, a PR, a set of changed files, a design doc, a specific feature). If the user says the trigger phrase but the target is ambiguous — "judgment day on this" with multiple candidate targets in view, or no target at all — ask one scope question and stop there. Don't guess at scope for something this deliberate.

Watch for two false-positive traps: a trigger phrase used in an unrelated context (a "judgment day" meeting that has nothing to do with code), and a reference to a *past* run ("what came out of yesterday's judgment day?") rather than a request to start a new one. Neither of those should launch the protocol.

## Entry gate

- If the chat names no concrete target (diff, PR, file set, design doc, feature), stop after the one scope question and wait. Do not search the repo for review candidates.

This protocol replaces your normal review process for that target — don't also run an ordinary single-pass review alongside it, and don't fall back to a normal review if this protocol stalls. If it can't proceed, escalate (see Decision Gates) rather than quietly downgrading to something lighter.

## Hard rules

These aren't stylistic preferences — each one closes off a specific way this protocol degrades into "just review it twice" or "review it once and pretend you reviewed it twice."

- **Freeze the target before judging.** Snapshot exactly what's being reviewed (the diff, the file contents, the spec) before launching either judge. If the target can change mid-review (e.g. someone keeps editing the file), the two judges may end up reviewing different things without anyone noticing — freeze it explicitly instead.
- **Judges must be blind to each other.** Launch both judges against the identical frozen target and identical review criteria, but neither judge should see the other's findings, prompt, or existence while forming its own judgment. If your environment supports running agents in parallel (subagents, background tasks, multiple concurrent calls), use that. If it only supports one agent at a time, run them sequentially but keep the first judge's output completely out of the second judge's context — sequential-but-blind still satisfies this rule; sequential-and-informed does not.
- **Each judge returns one complete, neutral findings report and stops.** A judge's job is to find and report issues, not to fix them, not to argue for its own importance, and not to soften findings to seem agreeable. Wait for both reports in full before doing anything else — never act on a partial or single judgment.
- **Only merge and act at the orchestrator level.** The two judges don't talk to each other and don't see the merged ledger. You (or whoever is running the overall process) are the only one who reads both reports, merges them, and decides what happens next.
- **Only fix what both judges independently confirm as severe.** If both judges flag the same real problem, that's corroborated — worth fixing. If only one judge flags something, log it as a *suspect* finding, don't touch it. Two blind judges agreeing is the whole point; skip that and you've just paid double for a single opinion. Findings either judge marks as a minor suggestion or stylistic nitpick stay informational regardless of agreement — this protocol is for things that matter enough to block a merge, not a style pass.
- **Ask before the first fix round.** Even for confirmed severe findings, check with the user before applying fixes — they may want to fix it differently than you would, or may disagree that it's actually severe.
- **Cap it at two fix rounds and two re-judgments.** Round one: judges review, confirmed findings get fixed (with the user's go-ahead), then both judges re-review — but only the frozen ledger plus the fix delta, not the whole target again from scratch. If issues remain, you get one more fix-and-rejudge round. After that, whatever's left gets escalated, full stop — this protocol is not allowed to loop indefinitely chasing a clean pass.
- **End in exactly one of two states.** Every run of this protocol terminates in either `JUDGMENT: APPROVED ✅` or `JUDGMENT: ESCALATED ⚠️`. There's no quiet third option where you just stop talking about it.

## Decision gates

Work through these as they come up — don't wait until the end to notice one applies.

| Situation | What to do |
|---|---|
| Target is unclear or ambiguous | Ask one scope-clarifying question, then stop and wait for the answer. |
| Both judges independently confirm the same severe finding | Tell the user what was found and by whom, and ask before fixing it. |
| Only one judge reports a finding | Record it as a suspect finding in the ledger. Do not fix it unilaterally — you can mention it to the user as a lower-confidence note, but it doesn't go through the fix pipeline. |
| The two judges flatly contradict each other on the same point | Don't try to adjudicate between them yourself — present both positions to the user and let them decide. |
| A scoped re-judgment still finds the same confirmed issue after round one's fix | You may run the final (second) fix round, using the same ask-first rule. |
| Anything is still unresolved after two fix/re-judge rounds | Stop. Emit `JUDGMENT: ESCALATED ⚠️` with the outstanding items — don't attempt a third round. |

## Execution steps

1. **Confirm the target and freeze it.** State exactly what you're reviewing (files, diff range, spec version) so it's unambiguous, and treat that snapshot as fixed for the rest of the process.
2. **Define shared review criteria once.** Both judges need the same brief — what to look for (correctness, security, architecture, whatever's relevant to this target), and what counts as severe vs. suggestion. Write this once and hand it identically to both judges.
3. **Launch both judges blind and in parallel** (or sequential-but-isolated if your environment can't run two agents at once — see Hard Rules). Each judge gets: the frozen target, the shared criteria, and nothing about the other judge. Each judge returns a structured findings report (see Judge Report Format below) and nothing more.
4. **Merge into one ledger.** Once both reports are in, combine them yourself. For each finding, mark it `confirmed` (both judges independently raised substantially the same issue), `suspect` (only one judge raised it), or `contradiction` (judges disagree about the same point). Route each per the Decision Gates table above.
5. **Round one fix, if needed.** For confirmed severe findings, ask the user before fixing. Apply only what's confirmed and severe — leave suspects and suggestions alone.
6. **Scoped re-judgment.** Send both judges back, but only over the frozen ledger plus the fix delta (what changed and why) — not the entire target again. This keeps the second pass focused on "did the fix work, did it break anything" rather than re-litigating everything from zero.
7. **Round two, if still needed.** If confirmed issues remain, run one more fix round (ask first) and one more scoped re-judgment. This is the last one — no further rounds.
8. **Emit the verdict.** Produce the Output Contract below, ending in exactly one of the two terminal states.

## Judge report format

Each judge should return something like this — keep it structured so merging is mechanical, not interpretive:

```
## Judge [A/B] Findings — [target identity]

### Severe
- [finding]: [what's wrong, where, why it matters]

### Suggestion / Minor
- [finding]: [brief description]

### Notes
- [anything about scope, assumptions, or things the judge couldn't verify]
```

## Output contract

At the end of the run (or when escalating early per a decision gate), report:

- **Target identity** — what was reviewed
- **Round reached** — 1 or 2
- **Counts** — confirmed / suspect / contradiction / suggestion findings
- **What was fixed** — the correction(s) applied, if any, and in which round
- **Outstanding items** — anything unresolved, if escalating
- **Final line** — exactly one of:
  - `JUDGMENT: APPROVED ✅`
  - `JUDGMENT: ESCALATED ⚠️`
