# artefact

Deterministic verification and proof commands for plan and proof artefacts. Python 3.9, standard library only, `git` as the only external call, no network access and no `gh` dependency.

A skill asks this command to create, check, seal, verify, archive, and track plans, to run and require proof evidence, to validate a spec, and to freeze and settle a review.

## Install

From a checkout, without installing anything. Run this from `dev-tools/artefact`:

    bin/artefact --version

As a command on `PATH`, editable, so a checkout edit takes effect immediately. Run this from the repository root:

    uv tool install --editable dev-tools/artefact

From PyPI:

    uv tool install chewcw-artefact

`uv tool install` writes its shim to `~/.local/bin`. If a non-interactive shell cannot find
`artefact`, that directory is the reason — it has to be on `PATH`.

One command, no install:

    uvx --from chewcw-artefact artefact

## Commands

    artefact plan create --name NAME [--issue N]
    artefact plan check DIR
    artefact plan seal DIR
    artefact plan verify DIR
    artefact plan archive --issue N --keep DIR [--dry-run]
    artefact plan progress --plan DIR --init --isolation TEXT [--claim-issue N --artefact PATH]
    artefact plan progress --plan DIR --task N --status complete|blocked [--note TEXT]
    artefact plan progress --plan DIR --report --task N
    artefact proof run [--plan DIR] [--name LABEL] -- <command>
    artefact proof run --spec FILE [--plan DIR]
    artefact proof require [--plan DIR] [--spec FILE]
    artefact hooks install [--force]
    artefact spec check FILE [--outside-reason TEXT]
    artefact spec drift FILE [--plan-index FILE] [--target REF]
    artefact review freeze --range A..B [--plan DIR]
    artefact review freeze --commit SHA [--plan DIR]
    artefact review freeze --files PATH... [--plan DIR]
    artefact review freeze --diff FILE [--plan DIR]
    artefact review check-ledger FILE [--file]
    artefact review settle LEDGER --finding N --disposition VALUE --evidence TEXT [--force]
    artefact review status LEDGER
    artefact --version
    artefact format --kind KIND --target file|issue [--body-only]
    artefact format --kind KIND --check FILE
    artefact format --kind KIND --write FILE

Kinds print with `artefact format --kind <kind> --target file` for every registered kind.
`--body-only` renders the body without frontmatter. It works only with render. Combined with `--check` or `--write`, the command exits 2.
Findings print as `path:line: CODE message`. Exit codes are 0, 1, and 2.
The tool needs only local files.

Plan commands: `plan create/check/seal/verify/archive/progress`. Proof commands: `proof run/require`. Hook command: `hooks install`. Spec commands: `spec check/drift`. Review commands: `review freeze/check-ledger/settle/status`.

## Path resolution

Commands resolve `plans`, `sdd`, and `seal` through `ai-path env` when `ai-path` is on `PATH`. Without `ai-path`, they use the same `.ai-paths` keys, environment variables, and defaults.

Plan files stay sealed and unchanged during execution. Execution state is written outside the plan directory.

## Exit codes

- `0`: success.
- `1`: refusal or findings. Every refusal names the failed condition and the fixing command.
- `2`: environment failure.

## Testing

    tests/test.sh

Self-contained: builds scratch git repos, asserts on printed paths and exit codes, touches no
network. Needs `bash`, `python3`, `git`.

## Releasing

1. Bump `__version__` in `artefact/__init__.py`. That is the only place the version lives;
   `pyproject.toml` reads it from there.
2. Run `bash tests/test.sh` and confirm it passes. Skills need no change: they install `@latest`
   and name no version.
3. Commit, then tag that commit: `git tag artefact-v<version> && git push origin artefact-v<version>`.
   The `release artefact` workflow publishes to PyPI over OIDC, with no stored token.
4. Confirm: `uv tool install chewcw-artefact@<version>` and `artefact --version`.

The prefix must match the tool's directory name, and the version in the tag must match
`__version__` — a tag is also the integrity check, because a commit cannot change.
