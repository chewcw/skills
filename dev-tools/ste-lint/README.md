# ste-lint

One deterministic linter for the structural STE rules. Python 3, standard
library only, no third-party dependency.

This code came from the `asd-ste100` skill linter. The skill carried
version 0.4.0 at the move. The skill now calls this command.

## Install

From a checkout, run `bin/ste-lint --version` from `dev-tools/ste-lint`.
From PyPI, run `uv tool install chewcw-ste-lint`.

## Commands

    ste-lint FILE [FILE ...]
    echo "text" | ste-lint [--json]
    ste-lint --baseline 5 FILE
    ste-lint --disable passive-voice,present-perfect FILE
    ste-lint --selftest
    ste-lint --version

`--baseline N` passes when hard findings do not exceed N. The default is 0.
Exit codes: 0 within the baseline, 1 above it, 2 for usage or file errors.
Advisory findings never fail a run. Hedge and modality text stays unflagged.

## Testing and releasing

Run `bash dev-tools/ste-lint/tests/test.sh` from the repository root.
To release, list `git tag --list 'ste-lint-v*'`, pick the next number above
the highest tag, and stop if that tag exists. Write `__version__` in
`ste_lint/__init__.py`. That line is the only place the version lives. Commit,
then tag. The release workflow publishes to PyPI over OIDC.
