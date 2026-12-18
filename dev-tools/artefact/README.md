# artefact

Deterministic verification and proof commands for plan and proof artefacts. Python 3.9, standard library only, `git` as the only external call, no network access and no `gh` dependency.

A skill asks this command to create, check, seal, verify, archive, and track plans, and to run and require proof evidence.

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

    artefact plan create --kind implementation|fix|hotfix --title TEXT --issue INT [--issue INT ...] [--follow-up-from PATH] [--base-commit SHA]
    artefact plan check --plan PATH [--strict]
    artefact plan seal --plan PATH
    artefact plan verify --plan PATH [--index PATH]
    artefact plan archive --plan PATH [--index PATH] [--reason TEXT]
    artefact plan progress --plan PATH [--task-id ID --status pending|in_progress|done]
    artefact proof run --proof-id ID --command CMD [--capture git-diff --capture test-log] [--note TEXT]
    artefact proof require --proof PATH [--require captures:name]
    artefact hooks install [--dry-run]
    artefact --version

Plan commands: `plan create/check/seal/verify/archive/progress`. Proof commands: `proof run/require`. Hook command: `hooks install`.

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
2. Move the version assertions in `tests/test.sh`. Skills need no change: they install `@latest`
   and name no version.
3. Commit, then tag that commit: `git tag artefact-v<version> && git push origin artefact-v<version>`.
   The `release artefact` workflow publishes to PyPI over OIDC, with no stored token.
4. Confirm: `uv tool install chewcw-artefact@<version>` and `artefact --version`.

The prefix must match the tool's directory name, and the version in the tag must match
`__version__` — a tag is also the integrity check, because a commit cannot change.
