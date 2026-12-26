---
name: security-review
description: Review a diff, feature, or design for security defects before merge. First threat-model the trust boundaries it touches. Then check the changed code against OWASP categories. Then check the dependencies it adds. Use it when the diff touches auth, sessions, permissions, money, user input, file or SQL access, secrets, crypto, or an external integration. Use it when a reviewer says "run the security lens". Use it when the code-review loop needs its security finding to cite a CWE instead of an opinion. Not a penetration test and not a compliance audit.
compatibility: Requires work-queue and artefact and skill-msg via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-artefact@latest artefact && uvx --from chewcw-skill-msg@latest skill-msg
---

# Security Review

Message blocks use `skill-msg render <type>` (`render <type> --help` gives values). Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. If that run fails, stop and report. A human-facing rendered block is chat text to print in the reply.

## Defaults

Every question names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

The security lens for the everyday review loop. `code-review` gives security
one line in a five-item list. This skill expands that line into a pass with
evidence, and hands findings to the same ledger.

Three steps, in this order: **who can reach this**, **what the changed code does
with it**, **what it pulled in**.

**Not this skill.** A full audit of a system you did not write, a pen test, or
a compliance mapping. Those want a human specialist with the system in
view.

## Entry gate

- Search the session and repo for the diff or design to check. Sources: files this session touched, the current diff, or a named PR.
- With a named input or one candidate, use it with no ask. State an inferred input in one line: `Took <input> because <evidence>. Reply <other input> to change it.` With no human, put that line in the report.
- With several candidates, ask once, with stop as the stated default: "What should I security-review? Give me the diff or design doc." Do not move until you get it. Default: stop. Name the missing input and end the run.
- Do not search the repo for auth or money code to review.

Zero candidates stop with the missing design named.
Several candidates ask once, with stop as the stated default.

## When

Run it when any of these is true for the diff or design:

- Auth, sessions, tokens, permissions, roles, or tenancy changed.
- Money, quotas, entitlements, or billing rules changed.
- User input reaches a query, a shell, a template, a file path, a URL, or a
  deserializer on the changed path.
- Secrets, keys, passwords, or crypto calls appear in the diff.
- A new dependency, a new external service, or a new inbound endpoint.
- The change widens what an unauthenticated or lower-privileged caller can do.

Skip it when the diff is docs, formatting, a test-only change,
or generated code. Say which applied — do not skip silently.

## Where it sits

| Skill | Owns |
|---|---|
| `code-review` | the loop, the frozen diff, the ledger, the receiving discipline |
| **`security-review`** | the security findings for that diff, with CWE ids |
| `over-engineering-review` | complexity only. Never security |
| `dual-blind-review` | escalation when a security finding is contested or stakes are high |

Do not re-derive the diff. Take the one `code-review` froze. If you are
here without a review loop, freeze your own: run `uvx --from chewcw-artefact@latest artefact review freeze --range BASE..HEAD` and use the `file:` path.

## Step 1 — Threat model what the diff touches

Not the system. Only the boundaries the changed code sits on or creates.

Write these five lines before reading the code for defects:

Render the threat model in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render security-review-threat-model`, passing `assets`, `actors`, `boundaries`, `entrypoints`, and `change_in_posture`.

If you cannot name an actor for an entrypoint, that is a finding: an
unreachable-by-design path and a forgotten-auth path look identical in code.

STRIDE is a checklist for `Boundaries`, not a section to fill in. Ask it per
boundary and keep the categories that apply.

## Step 2 — Check the changed code

Scope is the diff, plus the smallest call path to judge it. Never audit
the repo. Findings outside the diff get parked, not chased.

The categories, with what each looks like in a diff rather than in a lecture, are
in `references/owasp-diff-checks.md`. Read it before step 2 rather than recalling
it — the value is the diff-shaped tell for each category, not the category.

Four checks that catch most findings:

1. **Every new entrypoint has a stated authz decision.** Not "the middleware
   covers it" — the line that covers it. A new route is the most common
   place a check is missing.
2. **Every new sink has a stated encoding or parameterisation.** Query built by
   concatenation, shell built from variables, path joined from input, HTML
   interpolated. Name the call that makes it safe or the finding is real.
3. **Every new secret has a stated origin.** In the diff, in a log line, in an
   error message, in a URL, in a fixture. A secret in a fixture is a leak.
4. **Every new dependency was asked why.** A package pulled in for one function
   is one supply-chain entry more than the code needed.

## Step 3 — Check what it pulled in

For each added or upgraded dependency:

- Does a known advisory apply to the version in the lockfile. Query the
  ecosystem's database (GitHub Advisory, OSV, or the package manager's
  audit command). Do not guess from memory. Do not cite a CVE you did not
  look up.
- Is it maintained, and is it the package. A near-name typo of a popular
  package is a supply-chain finding, not a nit.
- What does it reach. A build-time devDependency is a different risk from a
  runtime dependency that parses untrusted input.

If no dependency changed, say "no dependency movement" and move. Do not
padding-audit a lockfile that did not move.

## Findings

Same ledger shape as `code-review`, one line each. The addition is the id.

Render each finding in the reply with `uvx --from chewcw-skill-msg@latest skill-msg render security-review-finding`, passing `severity`, `location`, `cwe`, `what`, and `why_reachable`.

Use `uvx --from chewcw-artefact@latest artefact review check-ledger` on findings.

- **Severity by reachability, not by category.** A SQL injection behind
  `is_admin` and an internal-only cron is not the same as one on the public
  route. Say which you are looking at.
- **Every finding cites a CWE.** No id, no finding. An uncited security concern
  is an opinion and belongs in the review as a question, not as a finding.
  `code-review`'s rule applies unchanged: an uncited finding is an opinion.
- **No exploitation steps beyond what the fix needs.** Name the reachable path
  in one line. Do not write a working exploit, do not include a payload that
  only works against production, and do not reproduce a live secret's value —
  cite the file and line, and say "rotate this" when it is a real credential.
- **No pre-dismissal in the request.** If you believe a finding is wrong, it
  goes in the ledger and comes back to be refuted with evidence.

## Receiving

Findings settle as `code-review` says: verified with a test that fails
before the fix, or refuted with the code path, the contract line, or the
framework behaviour that makes the concern inapplicable. "The framework handles
it" is a refutation only with the version and the setting that make it true.

A security fix out of the diff's scope is parked, not fixed.
`/skill:capture` when installed. Otherwise:

```bash
uvx --from chewcw-work-queue@latest work-queue create --title "<what>" --body-file /tmp/finding.md --kind kind:bug
uvx --from chewcw-work-queue@latest work-queue park --issue N --to human:triage --reason "security finding outside this diff"
```

A **proven live exposure** is the exception and stops the loop. Rotate first,
then fix, then file. Tell the human in the same message, not in a summary later.

Run it with uvx — no local install needed. Check it with
`uvx --from chewcw-work-queue@latest work-queue --version`, and include that version in your report:

    uvx --from chewcw-work-queue@latest work-queue docs

The labels, gates and drift rules are printed by `uvx --from chewcw-work-queue@latest work-queue docs`.

## Security as a merge gate

A security finding is not deferred for convenience. The split:

| Severity | Gate |
|---|---|
| Critical (reachable, exploitable by the actor you named) | blocks the merge |
| Important (needs a precondition that exists in this repo) | blocks the merge, or gets a written acceptance from the human |
| Minor (hardening, defence in depth) | defers like any Minor, and is recorded |

A written acceptance is a line in the PR naming the risk and who accepted it.
Not a shrug, not a "later".

## Red flags

- A threat model with no `Actors` line, or an entrypoint with no stated caller.
- Step 1 run on the whole system instead of the diff's boundaries.
- A finding with no CWE, or a CWE cited from memory without the code to back it.
- A new route, handler, or endpoint with no authz line found and no finding filed.
- "The framework handles it" with no version and no setting.
- A dependency advisory quoted from memory instead of looked up.
- A real secret's value pasted into the review.
- A working exploit written out beyond what the fix needs.
- Severity assigned by category rather than by who can reach it.
- Security findings routed to `over-engineering-review`, which owns complexity only.
- Re-deriving the diff instead of taking the frozen one from `code-review`.

## Verification

Before reporting the pass done:

- [ ] The five threat-model lines are written, and every entrypoint has an actor.
- [ ] Every new entrypoint names its authz decision, or has a finding.
- [ ] Every new sink names its encoding or parameterisation, or has a finding.
- [ ] Every new secret has a stated origin, and none appears in the diff or a log.
- [ ] Every added or upgraded dependency got the advisory lookup, or the diff has
      no dependency movement and says so.
- [ ] Every finding carries a severity, a `file:line`, and a CWE id.
- [ ] Every Critical and Important is either fixed, or has a written human
      acceptance naming the risk.
- [ ] Out-of-scope findings are parked at `human:triage`, and the message says so.
- [ ] The pass names which of the `When` triggers applied, or why it was skipped.

## See Also

- `references/owasp-diff-checks.md` — the categories as diff-shaped tells
- `code-review` — the loop this lens plugs into
- `dual-blind-review` — when a security finding is contested or stakes are high
- `systematic-debugging` — when a finding needs a reproduction before it is believed

## Next skill

- If a security finding is contested or the stakes are high: `dual-blind-review` - pass the finding and its evidence line.
- If a finding needs a reproduction before it is believed: `systematic-debugging` - pass the finding and the suspected code path.
