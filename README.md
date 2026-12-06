# skills

Agent Skills, and the CLIs they call.

`skills/` holds the skills, `dev-tools/` the published tools, `scripts/` the repository checks.

## Install a skill

    git clone git@github.com:chewcw/skills.git
    cp -r skills/triage ~/.agents/skills/

## Install the tools

    uv tool install chewcw-work-queue
    uv tool install chewcw-ai-path

The commands are `work-queue` and `ai-path`; the distribution names carry the `chewcw-` prefix.
`uv tool install` writes its shim to `~/.local/bin`, which has to be on `PATH`.

This installs the latest release. Each skill states the exact version it needs in its
`compatibility:` line, and a skill's gates must not change between two calls, so install what the
line names when the skill depends on it.

One command, no install:

    uvx --from chewcw-work-queue work-queue docs

Installs pinned to a `chewcw/dev-tools` tag still resolve.

## Verify

    python3 scripts/validate_skills.py
    python3 scripts/bump_tool_ref.py --check
    bash scripts/test_bump_tool_ref.sh
    bash dev-tools/work-queue/tests/test.sh
    bash dev-tools/ai-path/tests/test.sh

`gate.yml` runs the tool suites on Python 3.9, 3.11 and 3.14, the skill checks on 3.11, and a
packaging job that installs each tool into a bare interpreter.

## Release a version

1. Bump `__version__` in `dev-tools/<tool>/<module>/__init__.py`.
2. Move the version assertions in that tool's `tests/test.sh`.
3. Run `python3 scripts/bump_tool_ref.py`, then commit.
4. Tag `<tool>-v<version>` and push the tag.

Each tool publishes from its own workflow file: PyPI keys a trusted publisher on the workflow
filename, and the release files share the `pypi` environment. Authentication is OIDC, so no token is
stored.

Rules for changing a skill live in `AGENTS.md`.
