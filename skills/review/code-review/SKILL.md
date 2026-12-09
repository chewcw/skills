---
name: code-review
description: Everyday code review loop — freeze the diff, dispatch a context-free reviewer subagent, act on findings with evidence. Use after completing a task, feature, or unplanned change and before merge; subagent-driven-development runs this per-task and once at branch end; dual-blind-review is the heavyweight escalation when stakes or contested findings warrant two blind judges. Runs over-engineering-review and security-review as extra lenses on the same frozen diff. Also handles the receiving half — a reviewer flagged something and you have to verify or refute it, "a reviewer flagged this, I do not think it is right", "handle the review findings", "settle these findings".
compatibility: Requires work-queue on PATH. Install with uv tool install chewcw-work-queue@latest
---

# Code Review

A review loop for routine work. One reviewer, fresh eyes, findings settled by
evidence. High-stakes targets still go to `dual-blind-review`; this skill is the
everyday default.

## When

- After each task in `subagent-driven-development` (that skill owns the
  per-task loop; this skill defines the reviewer's payload and the receiving
  discipline).
- After `executing-plans` finishes all tasks, once on the whole branch.
- After any unplanned change (bug fix, quick ask) before commit or merge.
- Once per PR before `finish-branch` presents its menu.

Do not stack reviews of the same diff. One loop per diff; escalate instead of
repeating.

## Entry gate

- If the chat has no diff target (branch range, PR number, commit range, or changed files) and no contract (task file, spec section, or pasted ask), stop and ask: "What should I review? Give me the diff target and the contract." Do not move on until you get both.
- Do not hunt `git log` for something to review. Do not pick a recent branch.

## The Reviewer Request

Freeze the target and dispatch a reviewer subagent that did not write the
code and carries none of the implementer's context. It judges what a
stranger can judge.

The request payload has five paths, always all five:

| Path | Why |
|---|---|
| 1. The diff — a file holding `git diff BASE..HEAD` (`git diff -U10`) | the target, frozen |
| 2. The plan task file, or the spec file, or the human's ask pasted verbatim | the contract |
| 3. Test command + the implementer's test-run output | the evidence, so the reviewer checks claims, not reruns |
| 4. Repo conventions the reviewer must judge against (plan Global Constraints / spec conventions section) | the local standard |
| 5. The instruction: "review against the contract, return findings" | scope |

Reviewer output: a findings ledger, one line each — `severity (Critical /
Important / Minor), file:line, what, why`. Praise is not findings; keep one
short strengths line at most. No finding may be pre-dismissed in the request:
never write "ignore X" or "don't flag Y". If you believe a finding is wrong,
it comes back and you refute it below.

## What It Reviews Against

In order of authority. A finding cites the anchor it violates; an uncited
finding is an opinion.

1. **The contract** — the task's Deliverable/Acceptance statements, or the
   spec's acceptance criteria. Missing requirement = Critical, extra
   unrequested behavior = Important (scope creep).
2. **Test traceability** — every contract line maps to a passing test that
   names that behavior. A criterion with no test is a finding, even if the
   suite is green.
3. **Correctness** — bugs, unhandled errors, edge cases the contract implies.
4. **Security** — secrets in the diff, injection on changed paths, authz
   changes. One pass, only changed code.
5. **Self-containedness** — run the `comment-context-audit` short test on new
   comments and commit messages: could a reader with only this repo
   understand them?
6. **Test quality** — do the new tests assert behavior, could each fail, are
   any skipped/empty.

## The Second Lens: over-engineering-review

If the diff adds an abstraction, a new dependency, or speculative
flexibility, run `over-engineering-review` on the same frozen diff and
merge its findings into the ledger as Minor by default. It lives in this repo, so the lens is always present on a fresh restore.
Its boundaries hold: correctness and security never route through it. They stay in the main
pass. It lists findings. It applies nothing. The loop below settles them
like any other finding.

## The Third Lens: security-review

Axis 4 above is one line. When the diff touches auth, sessions, permissions,
money, user input that reaches a query or a shell or a path, secrets, crypto, a
dependency, or an external integration, that line is not enough.

Run `security-review` on the same frozen diff and merge its findings into this
ledger. It threat-models the boundaries the diff touches, checks the changed
code against the OWASP categories, and checks what the dependency movement
pulled in. Its findings carry a CWE id, so they cite an anchor like every other
finding here.

The boundary between the two lenses is the same one `over-engineering-review`
has: they list findings, they apply nothing, and the receiving discipline below
settles them. Two differences are worth knowing at hand-off:

- **A security finding can block the merge.** Its own rule is that Critical and
  Important findings gate the merge; Minor defers like any Minor.
- **Do not route security through the complexity lens, or the reverse.** Each
  skill declares the other out of scope, and neither may quietly absorb it.

When the diff matches none of those triggers, say so in one line and skip the
lens. Skipping is a decision; skipping silently is not.

## Example payload

```
review-package: /tmp/review-abc/diff.txt  # holds log, stat, full diff with -U10
contract: a plan file under $(ai-path plans)  # or a spec file, or a pasted ask
tests: npm test -- --runInBand  # exact command plus tail output
conventions: plan Global Constraints lines 12-20  # or spec conventions section
instruction: review against the contract, return findings as severity plus file plus line plus why
deferred: ledger deferred-minor lines  # parked items the final check triages
```

## Receiving Findings

The implementer (or the controller, on the implementer's behalf) engages
each finding. Two exits per finding, both with evidence:

- **Verified** — reproduce or confirm the defect, then fix it and point at
  the test or command that now covers it.
- **Refuted** — show the specific evidence: the code path, the test, the
  contract line that contradicts the finding. "I disagree" is not a refutation;
  "the spec says `status: ready` gates the move, see spec L42, the code
  matches" is.

No reflexive acceptance: a reviewer finding that survives a concrete
counter-argument should not be "fixed" into wrong code. No reflexive
dismissal: a finding you cannot refute in one specific sentence is probably
real. Sycophancy and stubbornness are both failures of this step.

A finding outside the diff's scope is neither fixed nor dismissed. Record it and park it
at `human:triage`, so the branch stays about the branch. Use `/skill:capture` when it is
installed. When it is not, `work-queue create --title "<what>" --body-file /tmp/finding.md
--kind kind:bug`, then
`work-queue park --issue N --to human:triage --reason "outside this diff"`. Say in the
review reply which of the two you did.

Install it once if the command is missing, then confirm with `work-queue --version`. Print that
version in your report:

    uv tool install chewcw-work-queue@latest

Where nothing can be installed, `uvx --from chewcw-work-queue@latest work-queue` runs it once —
`dev-tools/work-queue/README.md` carries both forms. The labels, gates and drift rules are printed by `work-queue docs`.

## The Loop

1. Triage the ledger: Critical and Important enter the loop; Minor goes to a
   deferred list for the end of the branch (never silently dropped).
2. Fix round: fix the open findings, rerun the covering tests (a one-line fix
   does not need the whole suite mid-loop — the full suite runs again at the
   verification gate).
3. Scoped re-review: reviewer sees only the fix diff (`FIX_BASE..HEAD`) and
   the open findings, verdicts each ADDRESSED / NOT ADDRESSED, and flags new
   breakage in the fix diff only. Out-of-scope observations join the
   deferred minors.
4. Cap: five fix rounds. Past the cap, adjudicate each open finding
   explicitly — refute with evidence and record the ruling, or stop and
   report BLOCKED with the finding and its history. Every ruling is recorded
   in writing. Silent drops are forbidden.

## Escalation

Hand to `dual-blind-review` when any of these hold:

- Stakes are high (auth, money, data loss, public API) — two blind judges
  earn their cost.
- The same finding is contested across two rounds without a decisive
  refutation on either side.
- Fix rounds converge but reviewers keep finding new Criticals — the
  problem may be the design, not the diff.

## See Also

- `dual-blind-review` — dual-blind escalation protocol
- `over-engineering-review` — the over-engineering lens
- `security-review` — the security lens, when the diff touches a trust boundary
- `comment-context-audit` — the self-containedness pass
- `verify-completion` — the green-suite gate before and after review
