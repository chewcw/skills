# ADR-001: Run every dev-tool call through uvx only

## Status

Accepted

## Date

2026-12-21

## Context

Skills run five dev-tools. The tools are `work-queue`, `ai-path`, `artefact`, `skill-msg`, and `ste-lint`.

Skill prose taught several runner forms at once. Some files allowed the bare command name on PATH. Some files allowed `uv tool install`. Many files carried a fallback for a missing tool. A bare local `work-queue` 0.24.0 failed on the `url` command in the #242 evidence. The uvx form at the latest release worked. A reader could not tell which form a run must use. A stale local tool failed late, after earlier steps had run.

Issue #241 added `python -m` entry points to all five tools. That made a python3 venv bootstrap possible as a second uniform form. The grill-to-spec interview for #242 tested that path and checked `pipx run` before it picked uvx.

## Decision

Every dev-tool call in skill prose, references, and bundled scripts uses one form:

`uvx --from <dist>@latest <cmd>`

No bare command name remains. No local tool install remains. No missing-tool fallback remains. A failed uvx run, or uvx missing, stops the run with a report.

The `@latest` suffix carries refresh. Uv documents that `@latest` requests the latest version and refreshes the cache. The form carries no `--refresh` spelling and no `--python` spelling. The uv resolver enforces each package python floor (`>=3.9`). Measured in the interview: forcing python 3.8 made uvx exit 1 naming `Python>=3.9`, with no old release installed.

## Alternatives Considered

- **Python3 venv bootstrap with `python -m <pkg>`.** Rejected. It makes every skill teach venv creation, install into the cache venv, a cache location, a stale rule, a Windows spelling, and a floor check. The prompt budget cannot grow to carry that text in every file. Measured: a fresh venv python answers "No module named ai_path" until pip installs the tool into it.
- **`pipx run`.** Rejected. It has the uvx shape and needs the `--spec` form for these packages, because the command name differs from the distribution name. Its run cache can hide a new release for 14 days. With its uv backend it hands the run to uv anyway.
- **Keep the mixed forms.** Rejected. The bare name on PATH is the form that failed in the #242 evidence. The mix also forces every file to carry allowance and fallback sentences that drift from each other.

## Consequences

- One spelling works on every platform, including Windows. No skill spells a venv path or a launcher.
- Each call runs the latest release. A new subcommand cannot answer "unknown command" from a stale cache.
- Skills carry no bootstrap code and no refresh rule. The word and lint baselines only move down.
- A machine without uv stops at the first tool call. The failure names uvx. No fallback step runs with a missing tool.
- Skills now depend on uv being installed and on the package index at cache refresh time.
- Changing the runner again means another sweep over the skill files. Bundled scripts share the same rule, so the sweep scope is visible from the form itself.
- The `python -m` entry points from #241 stay in the tools for repo-local tests. Skills do not teach them.
- `scripts/bump_tool_ref.py` owns the canonical form. It writes the compatibility lines and keeps pinned versions out.
