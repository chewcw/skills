# ai-path

The one owner of where an agent artefact is written. Python 3, standard library only, `git` as the
only external call, no third-party dependency.

A skill asks this command for a directory instead of naming one. A repository that keeps its
artefacts somewhere else edits one file, and no skill changes.

## Install

From a checkout, without installing anything. Run this from `dev-tools/ai-path`:

    bin/ai-path --version

As a command on `PATH`, editable, so a checkout edit takes effect immediately. Run this from the
repository root:

    uv tool install --editable dev-tools/ai-path

From PyPI:

    uv tool install chewcw-ai-path

`uv tool install` writes its shim to `~/.local/bin`. If a non-interactive shell cannot find
`ai-path`, that directory is the reason — it has to be on `PATH`.

## Commands

    ai-path <kind> [--name NAME] [--root DIR]   print the absolute directory, creating it
    ai-path env                                 print every directory as KEY=value
    ai-path docs                                kind, default directory, writer, reader
    ai-path ai-write <kind> --name FILE [--field KEY=VALUE]... [--force]
                                                write the frontmatter and the body from stdin
    ai-path --version

Kinds: `specs`, `plans`, `sdd`, `inbox`, `inline`, `evidence`, `intent`, `retros`, `out-of-scope`, `mockups`,
`research`, `ideas`, `roadmap`, `plan-pack`, `decisions`, `study`, `scratch`. `ai-path docs` is
the single description of them.

`ai-write` covers `specs`, `inbox`, `inline`, and `intent`, the four kinds whose frontmatter a
gate reads. `inline` holds the short spec-and-plan note the entry gate writes when the user
answers "inline" instead of filing an issue.
A kind without a frontmatter contract is refused, because inventing fields no gate reads is
ceremony.

Exit codes: 0 ok, 1 refused (unknown kind, a name that would leave the directory, an existing
file without `--force`), 2 no environment (no git checkout, missing argument).

## Configuration

One file at the git root, `.ai-paths`, as `key = value` lines. A blank value is not a value.
Precedence: environment, then `.ai-paths`, then the default.

| Key | Default | Environment variable |
|---|---|---|
| `specs` | `.ai/specs` | `QUEUE_SPECS_DIR` |
| `plans` | `.ai/plans` | `QUEUE_PLANS_DIR` |
| `sdd` | `.ai/sdd` | `AI_SDD_DIR` |
| `inbox` | `.ai/inbox` | `QUEUE_INBOX_DIR` |
| `evidence` | `.ai/evidence` | `AI_EVIDENCE_DIR` |
| `intent` | `.ai/intent` | `AI_INTENT_DIR` |
| `retros` | `.ai/retros` | `AI_RETROS_DIR` |
| `out-of-scope` | `.ai/out-of-scope` | `AI_OUT_OF_SCOPE_DIR` |
| `plan_index` | `00-index.md` | `QUEUE_PLAN_INDEX` |
| `seal` | `SEAL.sha256` | `QUEUE_SEAL_FILE` |
| `shared` | `true` | `AI_PATHS_SHARED` |

`AI_PATHS_FILE` names a different configuration file.

The environment names are the ones `work-queue` already uses, so one setting moves both tools.

## Worktrees

A gitignored directory under `.ai/` is shared: it resolves to the main checkout, found from
`git worktree list`, because a copy written inside a worktree is deleted with the worktree and
the queue in the main checkout can never see it. `shared = false` keeps a per-worktree copy. A
`docs/`-style path is never shared, because those files belong to the branch.

## Testing

    tests/test.sh

Self-contained: builds scratch git repos, asserts on printed paths and exit codes, touches no
network. Needs `bash`, `python3`, `git`.

## Releasing

1. Bump `__version__` in `ai_path/__init__.py`. That is the only place the version lives;
   `pyproject.toml` reads it from there.
2. Move the version assertions in `tests/test.sh`, then run `python3 scripts/bump_tool_ref.py` from
   the repository root, so every skill names the new version.
3. Commit, then tag that commit: `git tag ai-path-v<version> && git push origin ai-path-v<version>`.
   The `release ai-path` workflow publishes to PyPI over OIDC, with no stored token.
4. Confirm: `uv tool install chewcw-ai-path==<version>` and `ai-path --version`.

The prefix must match the tool's directory name, and the version in the tag must match
`__version__` — a tag is also the integrity check, because a commit cannot change.
