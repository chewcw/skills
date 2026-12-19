# skills

Agent Skills, and the CLIs they call.

`skills/` holds the skills, `dev-tools/` the published tools, `scripts/` the repository checks.

Skills are grouped by lifecycle stage, one folder per stage. The grouping is for readers; the
install unit is still the single skill folder.

| Folder | Stage |
|---|---|
| `meta/` | writing skills |
| `intake/` | inbound work |
| `define/` | intent, scope, spec, design |
| `plan/` | plans and handoff packs |
| `build/` | implementation |
| `review/` | review, debug, verification |
| `ship/` | commit, merge, release, retro |
| `knowledge/` | documentation, study, research |
| `writing/` | prose quality |
| `output/` | prototypes, mockups, readers |

## Install a skill

    git clone git@github.com:chewcw/skills.git
    cp -r skills/intake/triage ~/.agents/skills/

Copy the one skill folder, not the stage folder: a stage folder holds several skills, and each
one has to be able to work alone.

## Install the tools

    uv tool install chewcw-work-queue
    uv tool install chewcw-ai-path
    uv tool install chewcw-artefact
    uv tool install chewcw-ste-lint

The commands are `work-queue`, `ai-path`, `artefact`, and `ste-lint`; the distribution names carry the `chewcw-` prefix.
`uv tool install` writes its shim to `~/.local/bin`, which has to be on `PATH`.

Skills install `@latest` and carry no version. The tool is resolved again on every run, so the
same skill can reach a different release tomorrow. A skill that has to know which gates it ran
against prints `work-queue --version` in its report.

For a project that needs a fixed gate, pin it yourself:

    uv tool install chewcw-work-queue@0.10.0

One command, no install:

    uvx --from chewcw-work-queue work-queue docs

## Verify

    python3 scripts/validate_skills.py
    python3 scripts/bump_tool_ref.py --check
    python3 scripts/bump_tool_ref.py --audit
    bash scripts/test_bump_tool_ref.sh
    bash dev-tools/work-queue/tests/test.sh
    bash dev-tools/ai-path/tests/test.sh
    bash dev-tools/artefact/tests/test.sh
    bash dev-tools/ste-lint/tests/test.sh

`gate.yml` runs the tool suites on Python 3.9, 3.11 and 3.14, the skill checks on 3.11, and a
packaging job that installs each tool into a bare interpreter.

## Release a version

1. Bump `__version__` in `dev-tools/<tool>/<module>/__init__.py`.
2. Move the version assertions in that tool's `tests/test.sh`.
3. Tag `<tool>-v<version>` and push the tag.

No skill changes. Skills install `@latest` and name no version, so a release never touches them.

Each tool publishes from its own workflow file: `release-ai-path.yml`, `release-work-queue.yml`, `release-artefact.yml`, and `release-ste-lint.yml`. PyPI keys a trusted publisher on the workflow
filename, and the release files share the `pypi` environment. Authentication is OIDC, so no token is
stored.

Rules for changing a skill live in `AGENTS.md`.
