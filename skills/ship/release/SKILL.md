---
name: release
description: Take verified work the last mile. This covers the pre-release checklist, the version bump and tag, publish, deploy, staged rollout, and the rollback plan written before the deploy starts. Use it when the user says "release it", "tag it", "deploy", "publish this version", "cut a release", or "roll this out". Use it also when a merge has landed and someone has to make it live. Human-started only, because it changes production state. Not for writing PR text, release notes, or a changelog, which is ship.
disable-model-invocation: true
compatibility: Requires work-queue and ai-path and artefact via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact
---

# Release

## Defaults

Every question names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

`ship` writes text and stops. This skill is the part that changes state: the
version, the tag, the artefact, the deploy, the rollout.

**This skill is human-started** (`disable-model-invocation`). It never starts
because an agent noticed work was finished. Someone says to release. If you find
yourself without that sentence in this session, stop and ask.

Default: stop. No release runs without the request in this session.
No request sentence stops the run before version work.
Default is stop. A release needs the request in this session.

## The order that does not change

```
1. Preconditions    the tree is what you think it is
2. Rollback plan    written before anything changes
3. Version + tag    the artefact gets a name
4. Publish          the artefact leaves the machine
5. Deploy           the artefact reaches an environment
6. Check            the environment says it is healthy
7. Record           what shipped, where, and how to undo it
```

**A rollback plan you cannot execute is not a rollback plan.** Step 2 asks for
three things — the command, the version to return to, and who can run
it — and refuses a plan that names none.

## 1. Preconditions

Stop on the first failure. Do not proceed on a warning.

- **`verify-completion` ran on this tree this session**, and is green.
  Not "was green yesterday".
- **`ship`'s text is written**, or there is no changelog. If there is no
  user-facing surface, say so and skip.
- **A security pass ran** if the release touches auth, money, secrets, or a
  dependency. `security-review` on the range, or a human says it ran. A release
  is the last place a Critical finding is cheap to catch.
- **The target environment is named.** "Staging" and "production" differ.
  Never infer it from the branch name.
- **You are on the right commit.** The tag target must equal HEAD before the push.

## 2. Rollback plan, written first

Three answers, in the release notes file, before step 3:

| Question | Shape of an answer |
|---|---|
| How do we undo this? | The command, or "redeploy the previous tag", or "run migration 004 down" |
| What version do we return to? | The previous tag, by name |
| Who can run it, now? | A named person or role, available when the rollout is live |

If any answer is "we would figure it out", stop. That is a finding, not a
workaround.

A **roll-forward-only** change — an irreversible migration, a destructive
schema change, a one-way data transform — has no rollback. Allowed, but state it
as such, with the forward fix named and the data backup verified, before the
deploy. "Roll-forward only" written after the fact is not a plan.

## 3. Version and tag

Take the version scheme from the repo. Never invent one.
Version numbers come from remote tags only. Never read the local tag list for a number.
The scheme may declare its version in a file. It may also derive its version from the tag.

Pick patch, minor, or major by what changed, and say which and why in one line:

- **patch** — a fix, a message, docs, no new flag or behaviour a caller depends on
- **minor** — a new command, flag, option, or behaviour callers can rely on
- **major** — a break: a dropped or renamed public name, a changed default

Run the checker in `scripts/check_release_tag.py` before you cut.
Preflight runs at once before the tag. Check-tag runs on the pushed tag before publish.

```bash
python3 scripts/check_release_tag.py --repo . --tag-prefix <prefix> --version-file-pattern <pattern> --preflight --bump <kind>
python3 scripts/check_release_tag.py --repo . --tag-prefix <prefix> --version-file-pattern <pattern> --check-tag <tag>
python3 scripts/check_release_tag.py --repo . --tag-prefix <prefix> --derived-version --check-tag <tag>
```

Bind the project with one tag prefix and one version binding.
A tag is cut only from a commit already on the remote default branch.
Push the tag once. Read it back from the remote.
Never move a pushed tag. Never delete one. Never force-push one.
If the checker skill is not installed, repeat the same remote reads by hand.
The checker tests live in `scripts/test_check_release_tag.py` beside it.
Run them with `python3 scripts/test_check_release_tag.py`.

## 4. Publish

The artefact, to its registry. Bothered only if the project has one.

- Read the publish config before running it. Do not recall the command.
- Dry-run where supported, and read the dry-run output, not just the exit code.
- One artefact per release. Two publishes of the same version is a re-tag, and
  most registries refuse it — so the version was wrong at step 3.

## 5. Deploy and roll out

The shape, not the command. The command comes from the repo's docs.

| Stage | Gate to leave it |
|---|---|
| 1% or internal only | Error rate and latency at baseline |
| 10-25% | Same, no new alerts |
| 100% | Same, sustained |

**State the observation window in minutes before the rollout starts.** A rollout
with no window is unwatched.

Watch the metric this release could move, not a dashboard.
`references/rollout-gates.md` has window lengths and abort conditions.

## 6. Check the live thing

- The deployed version reports the version you tagged. Ask the artefact, not the
  pipeline.
- The health probe is green, and it is a probe that would fail if the app were
  broken. A 200 from a static page is not a probe.
- One request through the changed path, if the change has a user-facing
  surface.
- Logs and errors for the window, read, not assumed.

A deploy that "completed successfully" and a deploy that works are different
claims. Only the second is a release.

## 7. Record

One dated file, the release notes the person reads:

Requires `uvx --from chewcw-artefact@latest artefact`.

Render the skeleton with `uvx --from chewcw-artefact@latest artefact format --kind release-notes --target file`. Fill it. Its headings are Rollback plan, What shipped, Observation window, and Surprises. The rollback table comes from Step 2 in the skeleton. Store the filled file where this step stores it today.

The file carries version, tag, target environment, and commit. What shipped, one line per user-visible change. The rollback plan from Step 2, verbatim. The observation window and what the metrics did.

The file opens with version, tag, environment, and commit lines.

Where it goes is the repo's decision. `ship` resolves the changelog. If
there is no changelog, store the note with
`uvx --from chewcw-ai-path@latest ai-path put releases --name YYYY-MM-DD-HHMMSS-<version>.md`.

## What this skill never does

- Never deploys because a suite went green. A green suite is a precondition, not
  a request.
- Never force-pushes a tag or re-tags a published version.
- Never runs a migration without a backup verified in the same session.
- Never skips step 2 because the change "looks small".
- Never reports a release done from a pipeline exit code alone.

## Red flags

- A rollback plan with no command, target version, or named operator.
- A tag pushed before the version field was written.
- A version bumped by major when a caller was renamed but works.
- A deploy with no observation window, or one closed in under a minute.
- "It's only a small change" used to skip the rollback plan.
- Verification that reads pipeline status instead of the deployed artefact.
- A release with no notes record, so nobody knows what shipped.
- A security pass skipped on a release that moved auth, money, or a dependency.

## Verification

Before reporting the release done:

- [ ] `verify-completion` was green on this tree this session.
- [ ] The target environment was named by a human, not inferred.
- [ ] The rollback plan has all three answers, or "roll-forward only" is stated
      with the forward fix and a verified backup.
- [ ] The tag's target commit equals the verified commit.
- [ ] The dry-run or registry output was read, not just the exit code.
- [ ] Every rollout stage had its observation window, and the metric was read.
- [ ] The deployed artefact reports the tagged version.
- [ ] The release record exists, with the rollback plan in it.

## See Also

- `references/rollout-gates.md` — window lengths, abort conditions, metric choice
- `ship` — the text half of shipping: PR description, changelog, release notes
- `verify-completion` — the green-suite gate this depends on
- `security-review` — the pass a release with auth, money, or a dependency change needs
- `retrospective` — after a release that went badly, so the guardrail gets written

## Next skill

- If the release went badly: `retrospective` - pass the release record.
