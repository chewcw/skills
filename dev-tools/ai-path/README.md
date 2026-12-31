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
    ai-path project                             print name=, root=, source=flag|env|file|cwd
    ai-path put <kind> --name NAME [--force]    store the stdin body, print the ref
    ai-path get <kind> --name NAME              print the stored body
    ai-path list <kind>                         print the stored names, sorted
    ai-path address <kind>                      print the backend display string, e.g. fs:/abs/.ai/specs
    ai-path docs                                kind, default directory, writer, reader
    ai-path ai-write <kind> --name FILE [--field KEY=VALUE]... [--force]
                                                write the frontmatter and the body from stdin
    ai-path --version

Kinds: `specs`, `plans`, `sdd`, `inbox`, `inline`, `evidence`, `intent`, `retros`, `out-of-scope`,
`mockups`, `brainstorm`, `research`, `ideas`, `roadmap`, `plan-pack`, `decisions`, `glossary`,
`study`, `releases`, `candidate-constraints`, `fitness-functions`, `scratch`. `ai-path docs` is
the single description of them.

`ai-write` covers `specs`, `inbox`, `inline`, and `intent`, the four kinds whose frontmatter a
gate reads. `inline` holds the short spec-and-plan note the entry gate writes when the user
answers "inline" instead of filing an issue.
A kind without a frontmatter contract is refused, because inventing fields no gate reads is
ceremony.

Exit codes: 0 ok, 1 refused (unknown kind, a name that would leave the directory, an existing
file without `--force`), 2 no environment (no git checkout, missing argument).
`put`/`get` add a missing name (exit 1), and a project that cannot be identified exits 2 with
the reason.

## Projects

A call is for one project. `--project NAME|PATH` (or `AI_PATH_PROJECT`) decides; a name resolves
through `~/.config/ai-path/projects.toml` (`[projects.<name>]` with `root`, optional `settings`),
relocatable with `AI_PATH_HOME`. The working directory is the last resort. No match exits 2 with
the reason. `--root DIR` stays as an alias for an absolute `--project`; both together are refused.
`AI_PATHS_FILE`, when set, always names the settings file; it decides the root only when it sits
outside a checkout. `ai-path env` prints `AI_PATH_PROJECT=` and `AI_PATH_ROOT=` first, so a headless
caller can check the identity.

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
| `brainstorm` | `.ai/brainstorm` | `AI_BRAINSTORM_DIR` |
| `candidate-constraints` | `.ai/candidate-constraints` | `AI_CANDIDATE_CONSTRAINTS_DIR` |
| `fitness-functions` | `.ai/fitness-functions` | `AI_FITNESS_FUNCTIONS_DIR` |
| `intent` | `.ai/intent` | `AI_INTENT_DIR` |
| `retros` | `.ai/retros` | `AI_RETROS_DIR` |
| `releases` | `.ai/releases` | `AI_RELEASES_DIR` |
| `out-of-scope` | `.ai/out-of-scope` | `AI_OUT_OF_SCOPE_DIR` |
| `plan_index` | `00-index.md` | `QUEUE_PLAN_INDEX` |
| `seal` | `SEAL.sha256` | `QUEUE_SEAL_FILE` |
| `shared` | `true` | `AI_PATHS_SHARED` |
| `store` | `fs` | `AI_PATHS_STORE` |

`store.<kind>` overrides the backend per kind as a file setting only, and a non-`fs` backend
beside a location for the same kind is refused with exit 1.

`AI_PATHS_FILE` names a different configuration file.

The environment names are the ones `work-queue` already uses, so one setting moves both tools.

Artefact operations go through a store. The `fs` backend ships; it owns the directory table and the
worktree-sharing rule. `ai-path put`/`get`/`list`/`address` work for any backend. `ai-path <kind>`
prints a directory only for the `fs` backend; for another backend it exits 1 and names the kind.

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
2. Run `bash tests/test.sh` and confirm it passes. The tests read the version from
   `__init__.py`, so no test edit is needed. Skills need no change: they install `@latest`
   and name no version.
3. Commit, then tag that commit: `git tag ai-path-v<version> && git push origin ai-path-v<version>`.
   The `release ai-path` workflow publishes to PyPI over OIDC, with no stored token.
4. Confirm: `uv tool install chewcw-ai-path@<version>` and `ai-path --version`.

The prefix must match the tool's directory name, and the version in the tag must match
`__version__` — a tag is also the integrity check, because a commit cannot change.
