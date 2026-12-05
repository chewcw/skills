---
name: work-queue
description: The issue queue for agent work. Use when picking up agent-ready work, claiming an item so another runner does not take it, moving an issue between rungs (agent:spec, agent:plan, agent:build, human:triage, human:info), checking the pipeline for drift, or repairing drift. Every label write in the repo goes through scripts/queue.sh.
---

# Work queue

One script owns every label write. No skill, no agent, and no human should run `gh issue edit --add-label` by hand: a label that misses is invisible for days, and that is the failure this skill exists to remove.

## Read first

`references/pipeline.md` — the vocabulary, the edges between rungs, and what each gate checks. Read it before the first queue command in a session. It is the only place the labels are described.

## Hard rules

- **Missing labels are not a missing queue.** A repo with no queue labels is a fresh repo, not a repo without the workflow. Run `init` once (it is idempotent and creates the seven labels), then continue with `list`/`claim`/`move`. Only stop at exit 2 (no tracker). Say one line: `queue labels were missing; ran init to create them`.
- **Never apply a label by hand.** Use `queue.sh move`. It creates the label if the repo lacks it, applies it, removes the other queue labels, and reads back.
- **Exit 3 means the label did not land.** Report it. Do not retry blindly and do not report success.
- **Exit 1 is a gate refusal.** Say which criterion failed and what is missing. Never work around it by editing the label.
- **Exit 2 means there is no tracker.** Write the artefact, set `status: local-only`, and stop: no further queue command, no label by hand. One line to the user, then done. The contract is `references/pipeline.md` → No tracker.
- **The script never judges.** `spec-from-issue`, `grill-to-spec`, and `writing-plans` decide pass or fail, then call `move` or `park`. The one thing it checks on content is the file's own verdict: `gate: failed` blocks the move to `agent:plan`, and `reconcile` will not promote it. That is a contradiction check, not a judgement about the spec.
- **One item, one runner.** Claim before working. If `claim` exits 1, another runner won the item; pick the next one.
- **`reconcile` never invents an artefact.** It demotes to `human:triage` and says what is missing.

## Commands

Run the script from this skill's own directory (`scripts/queue.sh` next to this file — in a user-level install that is typically `~/.agents/skills/work-queue/scripts/queue.sh`). It acts on whatever repo your working directory belongs to, or set `GH_REPO=owner/name`. Never look for it at the target repo's root.

| Command | Does |
|---|---|
| `init` | create or repair the seven labels |
| `list --stage LABEL` | open issues at that rung, frontier only (blocked ones hidden) |
| `claim --stage LABEL [--issue N] [--harness NAME] [--session NAME]` | take one item; print its artefact path and the next skill |
| `move --issue N --to LABEL [--spec F \| --plan F] [--reason T]` | transition, with the rung's gate |
| `park --issue N --to human:triage\|human:info --reason T` | send to the human lane |
| `close --issue N --reason done\|wontfix\|dup\|deferred [--note T] [--of N] [--concept S]` | comment, close with the matching GitHub reason, strip the queue label; `wontfix` writes `.ai/out-of-scope/<concept>.md`, `deferred` leaves the `deferred` label |
| `icebox` | closed issues carrying `deferred`, one line each |
| `reopen --issue N --reason T` | reopen, drop `deferred`, park at `human:triage`, comment |
| `promote --file F` | create an issue from a `.ai/inbox/` capture, park it, record `issue: N` in the file |
| `verify` | drift, one line per finding, exit 3 |
| `reconcile` | repair drift from the artefacts |
| `triage --issue N` | print the context a routing decision needs; decides nothing |
| `migrate --map FILE` | one-shot `old->new` label mapping |

All commands accept `--dry-run`. Exit codes: 0 ok, 1 refused, 2 environment (no `gh`, not authenticated, no repo), 3 label did not land or drift found.

## Configuration

The script's knobs sit in one block at the top of `scripts/queue.sh`. Change them there; every env var exists for a repo whose layout differs, not for tuning a single run.

| Variable | Default | What it is |
|---|---|---|
| `QUEUE_MAX_ISSUES` | `800` | page size for every `gh issue list` call |
| `QUEUE_SPECS_DIR` | `.ai/specs` | where spec files live |
| `QUEUE_PLANS_DIR` | `.ai/plans` | where plan directories live |
| `QUEUE_PLAN_INDEX` | `00-index.md` | the plan file that carries `issue:` |
| `QUEUE_SEAL_FILE` | `SEAL.sha256` | the plan's integrity seal |
| `QUEUE_EXTRA_LABELS` | — | comma-separated labels `verify` must not flag as foreign |

If `MAX_ISSUES` is reached, `verify` is reading a truncated list and says so: fix the page size before trusting its output.

## The pickup loop

```bash
scripts/queue.sh list --stage agent:build
scripts/queue.sh claim --stage agent:build
```

`claim` prints the artefact and the skill that owns the next edge. Read that artefact. Do not reconstruct context from the issue thread: the thread is history, the artefact is the contract.

When your harness exposes a marker or you know your session, pass `--harness NAME` and `--session NAME` to `claim`. The claim comment then names them next to your login. The comment's first bullet is `- work: <rung>` (`spec`, `plan`, `build`, `triage`, `info`), taken from `--stage`, so a reader of the thread sees which kind of work the claim covers without opening the labels.

## Drift

```bash
scripts/queue.sh verify       # what is inconsistent
scripts/queue.sh reconcile    # fix it from the artefacts
```

Run `verify` when you pick up work, and after any `migrate`.

## Installing into a repo

- `assets/triage-label.yml` → `.github/workflows/triage-label.yml`. One step, `issues: write`. An issue opened with no `agent:`/`human:` label gets `human:triage`, so nothing unvetted can be built.
- Run `scripts/queue.sh init` once, or let the first `move` do it.

## Testing

`scripts/test.sh` runs the whole queue against a fake `gh`, with no network access. Run it after changing the script; it needs `jq` and `python3`.
