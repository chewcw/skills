# work-queue

The one place that writes a GitHub label for the agent queue. Python 3, standard library only,
`gh` as the transport, no third-party dependency.

## Install

From a checkout, without installing anything. Run this from `dev-tools/work-queue`:

    bin/work-queue --version

As a command on `PATH`, editable, so a checkout edit takes effect immediately. Run this from the
repository root:

    uv tool install --editable dev-tools/work-queue

From PyPI:

    uv tool install chewcw-work-queue

`pipx install chewcw-work-queue` works the same way if you prefer pipx.

`uv tool install` writes its shim to `~/.local/bin`. If a non-interactive shell cannot find
`work-queue`, that directory is the reason — it has to be on `PATH`.

### Without installing anything

`uvx` runs the tool in a throwaway environment, the way `npx` does:

    uvx --from chewcw-work-queue work-queue docs

It is the right form for a one-off. Install the queue itself, so every call in a session runs the
same binary. The repository README carries the install commands and the version policy.

The tool drives `gh`, so `gh` must be installed and authenticated. Every command that writes exits
2 with the reason when it is not.

A failure caused by a `gh` call prints one line naming what was attempted, the exact
invocation, and gh's exit status. gh's own stderr follows, indented two spaces. When a call is
safe to repeat, `work-queue` tries it once more and prints the first failure first, so a
transient failure is visible even when the retry succeeds.

## Commands

    work-queue docs                 print the pipeline reference: labels, rules, gates
    work-queue url --issue N   print the canonical issue URL
    work-queue init                 create or repair the label vocabulary
    work-queue list --stage LABEL   open issues at that rung, frontier only
    work-queue claim --stage LABEL  take one item, print its artefact
    work-queue record --issue N --artefact PATH   name the file a claim produced
    work-queue record-out-of-scope --spec F   append every never: bullet from a spec Out of Scope section
    work-queue create --title T --body-file F [--kind K] [--priority P] [--park LABEL] [--label L] [--allow-duplicate]
    work-queue comment --issue N --body-file F [--marker spec|triage]
    work-queue edit-body --issue N --body-file F
    work-queue sync-spec --spec F [--outside-reason TEXT]
    work-queue verify-spec-sync --spec F [--outside-reason TEXT]
    work-queue verify-slice --issue N --spec F --plan <dir>/00-index.md --branch B [--base REF] [--outside-reason TEXT]
    work-queue chronicle --issue N --step revalidate|plan-sealed --detail key=value [--detail key=value]
    work-queue link --issue N --blocked-by M   record that one issue waits on another
    work-queue link --issue N --parent M       record that one issue belongs to another
    work-queue kind --issue N --to kind:bug|kind:feature|kind:task|kind:epic
    work-queue priority --issue N --to priority:urgent|high|normal|low
    work-queue move --issue N --to LABEL
    work-queue revise-spec --issue N --spec PATH --reason TEXT
    work-queue park --issue N --to human:triage|human:info|human:question --reason TEXT
    work-queue close --issue N --reason done|wontfix|dup|deferred
    work-queue reopen --issue N --reason TEXT
    work-queue icebox               deferred work, one line per issue
    work-queue verify               drift, one line per finding
    work-queue reconcile            repair drift from the artefacts
    work-queue triage --issue N     context for the router; decides nothing
    work-queue promote --file F     turn an inbox capture into an issue
    work-queue publish-spec --spec F (--new --kind K --priority P | --issue N [--kind K] [--priority P]) [--topic T] [--label L] [--outside-reason TEXT]
    work-queue approve-spec --issue N --spec F [--outside-reason TEXT]
    work-queue approval-hash --issue N --spec F [--outside-reason TEXT]
    work-queue recover-spec --issue N [--write]
    work-queue search --query TEXT [--match keyword|regex] [--state open|closed|all] [--json [FIELDS]]
    work-queue migrate --map FILE   one-shot old->new label mapping

The `close` command refuses while a linked child is open. It closes a parent in
the same run when all children are closed, and stops at a planned parent.

`claim` names the coding tool from an ordered marker table.
`work-queue docs` holds that table and the session order.

`move` swaps labels in one combined edit. It prints phase timings to stderr.

publish-spec publishes a ready spec and routes it in one command. A new issue requires --kind and --priority. An existing issue uses its labels. Flags fill a missing label. A conflicting flag is refused. --label accepts extra labels only from the effective repo list. An unlisted label stops the publish before any write. A new issue title is the humanized topic. Hyphens and underscores become spaces. Only the first letter is capitalized. A topic with no words is refused before any write. The command posts the triage marker when absent. It moves a first publish to human:approve. `approve-spec` records the approval marker and routes the issue to agent:plan. `approval-hash` prints the approval hash for a spec and writes nothing. `move` and `claim` at agent:plan refuse without a valid approval marker. It appends the close-out line. It verifies the result. It prints the report. The build claim refuses work without the published spec marker and a valid seal. The build move refuses work without the published spec marker and a valid seal. A repeat publish is a no-op. A repeat publish never moves an issue back from agent:build. The tool reads dependencies from structured `blocked_by` edges only.

`revise-spec` records a human rejection of a ready spec, posts the reason on the issue, and moves the issue to `agent:spec`. A retry posts no duplicate comment and leaves a new assignee in place.

`sync-spec` rewrites the body of the issue a body-published spec names. For a comment-published spec it posts one new marked comment when the newest marked comment differs. It reads the issue and `spec_in` from the spec file. It changes no label or rung. A matching shape is a no-op success.

`verify-spec-sync` hashes the local spec against the published text. It prints both SHA-256 hashes and exits 0 only when they match. It exits 1 on drift, on an unpublished spec, and on a missing marker. It writes nothing. A drift refusal names sync-spec as the fix. It is read-only.

`verify-slice` aggregates slice acceptance. It runs marker, seal, bump, sync-clean, and slice-commits predicates. It prints one pass or fail line per predicate and exits 0 only when all five pass. It writes nothing. An unreadable tracker read exits 2. It is read-only.

`chronicle` posts one marked chronology entry for a step that runs between claims. The entry carries its detail lines and the claim identity copied verbatim. A caller without the current claim is refused. A repeat of the same entry posts nothing.

`publish-spec --new` is safe to retry. It adopts an open issue whose body is the same marked spec and records the issue in the spec file before it attaches labels. A label failure exits 3 naming the retry command.

`create` refuses a title that an open issue already carries. It ignores letter case and
repeated whitespace. The refusal names the existing issue and its URL.
`--allow-duplicate` skips only the title comparison. `--label` takes built-in labels as before. It takes extra labels only from the effective repo list. An epic and an issue parked at `human:question` or `human:info` refuse extra labels.

Exit codes: 0 ok, 1 refused (gate or lost claim), 2 gh missing, not authenticated, or no repo
resolved, 3 a label did not land or drift was found.

`--match regex` reads `--query` as a Python regular expression. The match ignores case, and
it covers each issue's title, body and label names. It does not cover comments, because the
pattern runs in this process over one page of issues. `--match keyword` is the default. It
passes the query to GitHub search, and that search does read comments.

The vocabulary is not repeated here. `work-queue docs` is the single description of it, and it
ships inside the package so an installed copy can print it.

## Installing into a repo

Once per target repo:

    work-queue init

`init` also names each configured extra label that GitHub lacks. It creates no project label.

Then copy `assets/triage-label.yml` to `.github/workflows/triage-label.yml` in the target repo.
It is the fail-closed step: every issue opened without an `agent:` or `human:` label gets
`human:triage`, so nothing unvetted can be built. Issues created already labelled are left alone.

## Configuration

| Variable | Default | What it changes |
|---|---|---|
| `QUEUE_TRACKER` | `github` | which tracker backend the queue drives |
| `QUEUE_PROJECT_OWNER` | empty | org login for project mode |
| `QUEUE_PROJECT_NUMBER` | empty | project number for project mode |
| `GH_REPO` | the repo `gh` resolves | which repo is operated on |
| `QUEUE_MAX_ISSUES` | `800` | page size, and when the truncation warning fires |
| `WORK_QUEUE_MOVE_BUDGET_SECONDS` | `120` | move time budget in seconds |
| `QUEUE_SPECS_DIR` | `.ai/specs` | where spec files live |
| `QUEUE_PLANS_DIR` | `.ai/plans` | where plan directories live |
| `QUEUE_PLAN_INDEX` | `00-index.md` | the plan index filename |
| `QUEUE_SEAL_FILE` | `SEAL.sha256` | the seal filename |
| `QUEUE_SEAL_TOOL` | detected | override the sha tool used to verify a seal |
| `QUEUE_INBOX_DIR` | `.ai/inbox` | where un-tracked captures wait |
| `QUEUE_LABELS_FILE` | `.work-queue/labels.txt` at the git top level | committed extra label list, one per line |
| `QUEUE_EXTRA_LABELS` | empty | comma-separated labels, used only when no list file exists |

### Org project board

- Enable project mode with `QUEUE_TRACKER=github-project` plus `QUEUE_PROJECT_OWNER` and `QUEUE_PROJECT_NUMBER`.
- A move sets the board status by stage token. A claim sets the board assignees.
- List JSON adds `status`, `estimate` and `release` in project mode only. Text output does not change.
- The tool never writes estimate or release fields.
- A board failure exits 3 and names the repair command. Running that command again is the repair.
- Set `QUEUE_TRACKER=github` to return to solo behaviour. No data moves back.

Artefact locations are resolved by `ai-path env` when `ai-path` runs; without it, the local table,
the `QUEUE_*` environment variables and `.ai-paths` at the cwd apply.

The seal check uses `sha256sum` when it exists and `shasum -a 256` otherwise, so a macOS machine
can verify a plan.

## Drift

`verify` reports V1–V20. V15 compares the spec base and touches against the repo default branch. `reconcile` repairs what needs no human judgement. A missing `kind:` is
reported and never guessed, because deciding what the work is takes a person.

## Testing

    tests/test.sh

Self-contained: it builds a scratch repo and a fake `gh`, asserts on printed output and exit codes,
and touches no network. Needs `bash`, `python3` and `jq`.

## Releasing

1. Bump `__version__` in `work_queue/__init__.py`. That is the only place the version lives;
   `pyproject.toml` reads it from there.
2. Run `bash tests/test.sh` and confirm it passes. The tests read the version from
   `__init__.py`, so no test edit is needed. Skills need no change: they install `@latest`
   and name no version.
3. Commit, then tag: `git tag work-queue-v<version> && git push origin work-queue-v<version>`. The
   `release work-queue` workflow publishes to PyPI over OIDC, with no stored token.
4. Confirm: `uv tool install chewcw-work-queue@<version>` and `work-queue --version`.

Tags are per tool, never per repo: a second tool at its own `0.1.0` gets `other-tool-v0.1.0`, and
neither tag blocks the other. The prefix must match the tool's directory name, and the version in
the tag must match `__version__` — a tag is also the integrity check, because a commit cannot
change.
