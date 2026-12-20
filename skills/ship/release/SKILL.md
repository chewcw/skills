---
name: release
description: Take verified work the last mile. This covers the pre-release checklist, the version bump and tag, publish, deploy, staged rollout, and the rollback plan written before the deploy starts. Use it when the user says "release it", "tag it", "deploy", "publish this version", "cut a release", or "roll this out". Use it also when a merge has landed and someone has to make it live. Human-started only, because it changes production state. Not for writing PR text, release notes, or a changelog, which is ship.
disable-model-invocation: true
compatibility: Requires work-queue and ai-path and artefact on PATH or via uvx. Run with uvx --from chewcw-work-queue@latest work-queue && uvx --from chewcw-ai-path@latest ai-path && uvx --from chewcw-artefact@latest artefact
---

# Release

## Defaults

Every question here names one default, marked `[default]` on one option.
Silence takes it. So does a run with no human present.
Say which default you took, and why, in one line.
A gate that decides whether work proceeds defaults to no.
A default never publishes, deletes, tags, merges, or rewrites shared history.

`ship` writes text and stops. This skill is the part that changes state: the
version, the tag, the artefact, the deploy, the rollout.

**This skill is human-started** (`disable-model-invocation`). It never starts
because an agent noticed work was finished. Someone says to release. If you find
yourself here without that sentence in this session, stop and ask.

Default: stop. No release runs without the request in this session.

## The order that does not change

The sequence is fixed because each step is hard to undo and easy to verify.

```
1. Preconditions    the tree is what you think it is
2. Rollback plan    written before anything changes
3. Version + tag    the artefact gets a name
4. Publish          the artefact leaves the machine
5. Deploy           the artefact reaches an environment
6. Verify           the environment says it is healthy
7. Record           what shipped, where, and how to undo it
```

**A rollback plan you cannot execute is not a rollback plan.** Step 2 asks for
three concrete things — the command, the version to return to, and who can run
it — and refuses a plan that names none of them.

## 1. Preconditions

Stop on the first failure. Do not proceed on a warning.

- **`verify-completion` has run on this tree in this session**, and is green.
  Not "was green yesterday".
- **`ship`'s text is written**, or the release has no changelog. If the project
  has no user-facing surface, say so and skip.
- **A security pass ran** if the release contains auth, money, secrets, or a
  dependency change. `security-review` on the release range, or a human says it
  ran. A release is the last place a Critical finding is cheap to catch.
- **The target environment is named.** "Staging" and "production" are different
  releases. Never infer which one from the branch name.
- **You are on the right commit.** `git rev-parse HEAD` and the tag's target
  agree before the tag is pushed, not after.

## 2. Rollback plan, written first

Three answers, in the release notes file, before step 3:

| Question | Shape of a real answer |
|---|---|
| How do we undo this? | The exact command, or "redeploy the previous tag", or "run migration 004 down" |
| What version do we return to? | The previous tag, by name |
| Who can run it, right now? | A named person or role, available when the rollout is live |

If the answer to any is "we would figure it out", stop. That is a finding about
the release, not a step to work around.

A **roll-forward-only** change — an irreversible migration, a destructive schema
change, a one-way data transform — has no rollback. That is allowed, but it must
be stated as such, with the forward fix named and the data backup verified, before
the deploy starts. "Roll-forward only" written after the fact is not a plan.

## 3. Version and tag

Take the version scheme from the repo, never invent one. Look for, in order: a
`version` field, a `VERSION` file, an existing tag series (`git tag -l | sort -V |
tail`), a `CHANGELOG.md` heading.

Pick patch, minor, or major by what changed, and say which and why in one line:

- **patch** — a fix, a message, docs, no new flag or behaviour a caller depends on
- **minor** — a new command, flag, option, or behaviour callers can rely on
- **major** — a break: a dropped or renamed public name, a changed default

This repo is the live example: renaming a skill and rewriting every caller was a
**minor**, because a caller pinned to the old name still works. Removing a
command would have been a **major**.

Then, and only then:

```bash
git tag -a <name> -m "<summary>"
git rev-parse --short <name>^{commit}   # must equal HEAD
```

**Tag after the version is written in one place, not before.** A tag on a commit
whose version field says something else ships an artefact that lies.

Push the tag only when the publish step needs it. A pushed tag in a repo with a
release workflow is itself a deploy.

## 4. Publish

The artefact, to its registry. Bothered only if the project has one.

- Read the publish config before running it. Do not recall the command.
- Dry-run where the tool supports it, and read the dry-run output rather than the
  exit code alone.
- One artefact per release. Two publishes of the same version is a re-tag, not a
  release, and most registries refuse it — which means the version was wrong at
  step 3.

A publish is not rollbackable on most registries. That is why step 2 came first.

## 5. Deploy and roll out

The shape, not the command. The command comes from the repo's own docs.

| Stage | Gate to leave it |
|---|---|
| 1% or internal only | Error rate and latency at baseline for the observation window |
| 10-25% | Same, plus no new alert firing |
| 100% | Same, sustained |

**The observation window is stated before the rollout starts**, in minutes. A
rollout with no window is a rollout nobody is watching.

Watch the metric that would move if this release were wrong — the one the change
touches — not a generic dashboard. `references/rollout-gates.md` has the window
lengths and the abort conditions.

## 6. Verify the live thing

- The deployed version reports the version you tagged. Ask the artefact, not the
  pipeline.
- The health probe is green, and it is a probe that would fail if the app were
  broken. A 200 from a static page is not a probe.
- One real request through the changed path, if the change has a user-facing
  surface.
- Logs and errors for the window, read, not assumed.

A deploy that "completed successfully" and a deploy that works are different
claims. Only the second is a release.

## 7. Record

One dated file, the release notes the next person reads:

Requires `artefact` on PATH or through `uvx --from chewcw-artefact@latest artefact`. With no tool, draft from the fallback headings in this file and say once that you fell back to hand drafting.

Render the skeleton with `artefact format --kind release-notes --target file`. Fill it. The rollback table comes from Step 2 in the same skeleton. Store the filled file exactly where this step stores it today.

Fallback headings, for a run with no tool: Rollback plan, What shipped, Observation window, Surprises. The file opens with version, tag, environment, and commit lines.

Where it goes is the repo's decision. `ship` already resolves the changelog. If
there is no changelog, store the note with
`ai-path put releases --name YYYY-MM-DD-HHMMSS-<version>.md` and say once that you fell back to it.
Where neither `ai-path` nor `uvx` is available, write `.ai/releases/<file>` and say once that you
fell back to it.

## What this skill never does

- Never deploys because a suite went green. A green suite is a precondition, not
  a request.
- Never force-pushes a tag, and never re-tags a published version.
- Never runs a migration without a backup verified in the same session.
- Never skips step 2 because the change "looks small".
- Never reports a release done from a pipeline's exit code alone.

## Red flags

- A rollback plan with no command, no target version, or no named operator.
- A tag pushed before the version field was written.
- A version bumped by major when a caller was renamed but still works.
- A deploy with no observation window, or a window that closed in under a minute.
- "It's only a small change" used to skip the rollback plan.
- Verification that reads the pipeline's status instead of the deployed artefact.
- A release with no notes record, so nobody can tell what shipped last Tuesday.
- A security pass skipped on a release that moved auth, money, or a dependency.

## Verification

Before reporting the release done:

- [ ] `verify-completion` was green on this tree, this session.
- [ ] The target environment was named by a human, not inferred.
- [ ] The rollback plan has all three answers, or "roll-forward only" is stated
      with the forward fix and a verified backup.
- [ ] The version was written in one place before the tag.
- [ ] The tag's target commit equals the commit that was verified.
- [ ] The dry-run or the registry's own output was read, not just the exit code.
- [ ] Every rollout stage had its stated observation window, and the metric was read.
- [ ] The deployed artefact reports the version that was tagged.
- [ ] The release record exists, with the rollback plan in it.

## See Also

- `references/rollout-gates.md` — window lengths, abort conditions, metric choice
- `ship` — the text half of shipping: PR description, changelog, release notes
- `verify-completion` — the green-suite gate this depends on
- `security-review` — the pass a release with auth, money, or a dependency change needs
- `retrospective` — after a release that went badly, so the guardrail gets written

## Next skill

- If the release went badly: `retrospective` - pass the release record.
