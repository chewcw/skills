---
name: code-review
description: Everyday code review loop. Freeze the diff, dispatch a context-free reviewer, and act on findings with evidence. It works on any target. Examples are a plan task, a PR, a commit range, a file set, or a pasted diff. The target may have a contract, or none. The skill accepts a named focus ("review this for readability / architecture / performance / error handling") that loads only that lens. Use it after you complete a task, a feature, or an unplanned change, and before merge. The `subagent-driven-development` skill runs it per task and once at branch end. `dual-blind-review` is the heavyweight escalation, when stakes or contested findings warrant two blind judges. It runs over-engineering-review and security-review as extra lenses on the same frozen diff. It also handles the receiving half. A reviewer flagged something and you have to check or refute it. Trigger phrases are "a reviewer flagged this, I do not think it is right", "handle the review findings", "settle these findings".
compatibility: Requires work-queue and artefact and skill-msg via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Code Review

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report.

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

A review loop for routine work. One reviewer, fresh eyes, findings settled by
evidence. High-stakes targets still go to `dual-blind-review`. This skill is the
everyday default.

Two things it does. It runs the **pipeline loop** when a change has a plan task or a
spec behind it. It runs a **standalone review** on anything else — someone else's PR, a
commit range, a file set, a diff pasted into the chat — and accepts a **named focus**
so the review can be asked for against one case.

## When

- After each task in `subagent-driven-development` (that skill owns the
  per-task loop. This skill defines the reviewer's payload and the receiving
  discipline).
- After `executing-plans` finishes all tasks, once on the whole branch.
- After any unplanned change (bug fix, quick ask) before commit or merge.
- Once per PR before `finish-branch` presents its menu.
- On demand, on any target: "review PR 42", "review the last three commits",
  "review this pasted diff", "review `src/billing`".
- On demand, against a named case: "review this for readability", "review the auth
  endpoints for error handling", "is this performance-safe".

Do not stack reviews of the same diff. One loop per diff. Escalate instead of
repeating.

**Read `references/review-playbook.md` for the full procedure of each stage below.**

## Target: what am I reviewing

Search the session and repo first for the target. Sources: files this session touched, the current diff, or a named PR.
With a named target or one candidate, use it with no ask. State an inferred target in one line: `Took <input> because <evidence>. Reply <other input> to change it.` With no human, put that line in the report.
With zero or several candidates, stop and ask. "What should I review — a PR, a diff, a file set, or a pasted snippet?" Default: stop and name the missing target. Moved to references/review-playbook.md.

Zero candidates stop with the missing target named.
Dead code deletion asks before any delete step.

## The Review Basis

Moved to references/review-playbook.md.

## Lenses

A lens is a named concern with its own reference file. Load only the lens that was named
or triggered, plus the baseline. The default review loads none of them.

| Lens | Loads when | Reference |
|---|---|---|
| readability | named, or the diff adds more than a few lines of logic | `references/lens-readability.md` |
| architecture | named, or the diff adds a module, a layer, an interface, or a dependency direction | `references/lens-architecture.md` |
| quality and reuse | named, or the diff adds a helper, parameter, flag, or state variable | `references/lens-quality.md` |
| performance | named, or the diff adds a query, an unbounded loop, or a client bundle change | `references/lens-performance.md` |
| error handling and concurrency | named, or the diff adds `try`/`catch`, `await`, a background task, a lock, or a retry | `references/lens-error-handling.md` |
| complexity | the diff adds an abstraction, a dependency, or speculative flexibility | `over-engineering-review` |
| security | the diff touches auth, sessions, permissions, money, user input reaching a query or a shell or a path, secrets, crypto, or an external integration | `security-review` |

The lens files are review-sized checklists, derived from MIT-licensed upstream projects and
named as such at the top of each file. They are checklists, not authority: this file wins
where they disagree. `references/THIRD-PARTY.md` carries the notices.

Say in one line which lenses loaded and which triggers did not fire. Skipping a lens is a
decision. Skipping it silently is not.

### If a lens skill is not installed

This skill must work alone. When `over-engineering-review`, `security-review`, or
`no-comments` is absent, run the inline version instead and say which you did:

- **Complexity** — hunt reinvented standard library, unneeded dependencies, speculative
  abstraction, dead flexibility. One line per finding: location, what to cut, what replaces
  it.
- **Security** — one pass over changed paths: secrets, injection, authz, untrusted input at
  boundaries. No CWE citation, so mark these findings as unverified against a standard.
- **No comments** — ask the question directly: does each new comment match an exception,
  or can the code say it alone?

### If no reviewer can be dispatched

When the reviewer subagent dispatch is refused or unavailable, do not stop the
review. Run a self-review on the same frozen payload, and mark the basis line and
the final report `self-review — no reviewer dispatched: <reason>`. The findings
ledger, lenses, and settlement loop stay unchanged. Never claim an independent
review.

## Verification

Moved to references/review-playbook.md.

## The Reviewer Request

Moved to references/review-playbook.md.

## Change sizing

Moved to references/review-playbook.md.

## Structural remedies

Moved to references/review-playbook.md.

## Dead code and dependencies

Moved to references/review-playbook.md.

## The Second Lens: over-engineering-review

Moved to references/review-playbook.md.

## The Third Lens: security-review

Moved to references/review-playbook.md.

## Example payload

Moved to references/review-playbook.md.

## Receiving Findings

Moved to references/review-playbook.md.

## The Loop

Moved to references/review-playbook.md.

## Escalation

Moved to references/review-playbook.md.

## Common rationalizations

Moved to references/review-playbook.md.

## Red flags

Moved to references/review-playbook.md.

## Review stages (pointers)

| Stage | Reference |
|---|---|
| target | `references/review-playbook.md#target-what-am-i-reviewing` |
| basis | `references/review-playbook.md#the-review-basis` |
| lenses | `## Lenses` (this file) |
| verification | `references/review-playbook.md#verification` |
| request | `references/review-playbook.md#the-reviewer-request` |
| receive | `references/review-playbook.md#receiving-findings` |
| loop | `references/review-playbook.md#the-loop` |
| escalate | `references/review-playbook.md#escalation` |

## Over-engineering-review lens handoff

If the diff adds an abstraction, a new dependency, or speculative flexibility, run
`over-engineering-review` on the same frozen diff and merge its findings into the ledger
as Minor by default. Correctness and security stay in the main pass. The receiving
discipline below settles them.

## Security-review lens handoff

When the diff touches auth, sessions, permissions, money, user input that reaches a
query or a shell or a path, secrets, crypto, a dependency, or an external integration,
run `security-review` on the same frozen diff and merge its findings into the ledger.
Findings carry a CWE id. Critical and Important gate the merge. Neither lens absorbs the
other.

## Receiving Findings (contract needle)

A finding outside the diff's scope is neither fixed nor dismissed. Record it and park it
at `human:triage`, so the branch stays about the branch. Use `/skill:capture` when it is
installed. When it is not, `uvx --from chewcw-work-queue@latest work-queue create --title "<what>" --body-file /tmp/finding.md
--kind kind:bug`, then
`uvx --from chewcw-work-queue@latest work-queue park --issue N --to human:triage --reason "outside this diff"`. Say in the
review reply which of the two you did. When one review files several finding tickets from the same diff, create one review parent first. Create it through `uvx --from chewcw-work-queue@latest work-queue create` with `--kind kind:task`. Give the title a `review:` prefix. Link each finding ticket as a **child of the review parent** as you file it. Report a failed link by child and parent number. One finding ticket alone creates no parent. Findings closed in the branch loop receive no ticket and no link.

Run it with uvx first — no local install needed. Check it with
`uvx --from chewcw-work-queue@latest work-queue --version`, and include that version in your report:

    uvx --from chewcw-work-queue@latest work-queue docs

The labels, gates and drift rules are printed by `uvx --from chewcw-work-queue@latest work-queue docs`.

## See Also

- `dual-blind-review` — the dual-blind escalation protocol
- `over-engineering-review` — the complexity lens
- `security-review` — the security lens, when the diff touches a trust boundary
- `no-comments` — the delete-first comment pass
- `verify-completion` — the green-suite gate before and after review

Each is a soft dependency. This skill's inline fallbacks above keep it working when any of
them is not installed.

## Next skill

- During this review, if the named focus is complexity: `over-engineering-review` - pass the same frozen diff.
- During this review, if the diff touches a trust boundary: `security-review` - pass the same frozen diff.
- During this review, for the comment check: `no-comments` - pass the new comments. Pass commit messages to the `commit` skill rules.
- If an Escalation condition in this skill holds: `dual-blind-review` - pass the frozen diff and the contested finding.
- After the review settles: `verify-completion` - pass the current tree.
