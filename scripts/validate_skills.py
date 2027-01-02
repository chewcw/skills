#!/usr/bin/env python3
"""Standalone-install gate for this skills repo.

A skill is one folder containing SKILL.md. Copying that folder alone to
~/.agents/skills/ must be enough. This script proves that, deterministically:

  1. No skill file references files outside its own skill folder
     (covers `../` escapes, `skills/name/...` prefixes, and
     `other-skill/assets/...` hard-coded folder names).
  2. Every skill-internal file a skill references actually exists,
     resolved from the referencing file (SKILL.md, references/,
     and script docs).
  3. All scripts still parse (bash -n, node --check, py_compile).
  4. Solo-install simulation: each skill is copied alone to a temp dir and
     every reference is re-resolved there.
  5. Behaviour contracts for the plan-execution skills: the claim, scratch
     dir, and report-file instructions those skills exist to enforce. A
     prose edit that drops one fails here instead of in a live session.
     See CONTRACTS below; `scripts/test_validate_skills.sh` proves each
     check can fail.
  6. STE prose check: a skill file is a prompt, so a semicolon or a 30-word
     sentence is a parse hazard. Uses the `ste-lint` tool source in
     `dev-tools/ste-lint/` and a per-file baseline that may only go down.
     See STE_BASELINE below.
  7. Connected-skill routes: each required route names its target skill in
     its `## Next skill` section and carries a not-installed fallback there.
     Every skill named in a Next skill section must exist in the roster.
     See REQUIRED_ROUTES below.

Stdlib only: python3 scripts/validate_skills.py [--skill <name>]

Exit 0 = pass. Exit 1 = fail, with the exact file:line for each hit.

NOT covered by code (workflow policy, stays in AGENTS.md):
  - "Do not commit unless asked." No test can check intent.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# Dirs that are never skills and never scanned.
SKIP_DIRS = {".git", ".ai", ".pi", ".freebuff", "__pycache__",
             ".pytest_cache", "node_modules", ".venv", ".worktrees"}

# Fixture data for fake projects used by evals, not skill references.
SKIP_SCAN_SUBPATHS = ("evals/files",)

# Maintainer notes, not agent instructions; may cite other skills as examples.
SKIP_FILENAMES = {"NOTES.md"}

# `../` refs that legitimately leave the skill folder, with the reason.
# (file relative to repo, ref) -> reason
DOTDOT_ALLOWLIST = {
    ("skills/knowledge/study-codebase/SKILL.md", "../study.html"):
        "output-relative: .study/answers/<slug>.html -> .study/study.html, "
        "not a skill file",
}

# Placeholders, tool invocations, output paths, external docs: never skill files.
SKIP_REF_PREFIXES = ("http://", "https://", "vscode://", "#", "/", "~",
                     "$", "<", ".ai/", "tmp/", "/tmp", "work-queue",
                     "gh ", "npm ", "npx ", "uv ", "git ")
SKIP_REF_CONTAINS = ("://",)
# Placeholder path components, e.g. `evals/files/x`.
SKIP_COMPONENTS = {"x", "..."}

SKILL_INTERNAL_PREFIXES = ("references/", "scripts/", "assets/",
                            "examples/", "evals/")
SKILL_INTERNAL_SUFFIXES = (".md", ".sh", ".py", ".js", ".cjs", ".ts",
                           ".html", ".css", ".json")

HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.S)
BACKTICK_RE = re.compile(r"`([^`\n]+)`")
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")


def find_skills() -> list[Path]:
    skills = []
    for root, dirs, files in os.walk(REPO):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        if "SKILL.md" in files:
            skills.append(Path(root))
            dirs[:] = []  # a skill is never nested inside another skill
    return sorted(skills)


def nested_skill_check() -> list[str]:
    """Fail when a SKILL.md sits below another SKILL.md."""
    holders = set()
    for root, dirs, files in os.walk(REPO):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        if "SKILL.md" in files:
            holders.add(Path(root))
    errors = []
    for holder in sorted(holders):
        for parent in holder.parents:
            if parent in holders:
                rel = (holder / "SKILL.md").relative_to(REPO).as_posix()
                errors.append(f"{rel}: nested SKILL.md inside another skill")
                break
    return errors


def in_skipped_subpath(path: Path, skill: Path) -> bool:
    rel = path.relative_to(skill).as_posix()
    return any(rel == s or rel.startswith(s + "/") for s in SKIP_SCAN_SUBPATHS)


def scan_files(skill: Path) -> list[Path]:
    """Skill files whose references count. Fixture data and notes excluded."""
    out = []
    for root, dirs, files in os.walk(skill):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for f in sorted(files):
            if f in SKIP_FILENAMES:
                continue
            p = Path(root) / f
            if in_skipped_subpath(p, skill):
                continue
            if p.suffix in (".md", ".html") or p.suffix in (
                    ".sh", ".py", ".js", ".cjs", ".ts") or p.name == "SKILL.md":
                out.append(p)
            elif p.suffix == "" and p.parent.name == "scripts":
                out.append(p)  # extensionless skill scripts
    return out


def raw_refs(text: str) -> list[tuple[int, str]]:
    """(line number, ref text) from backticks and markdown links."""
    text = HTML_COMMENT_RE.sub("", text)  # vendored-source headers, markers
    refs: list[tuple[int, str]] = []
    for i, line in enumerate(text.splitlines(), 1):
        for m in BACKTICK_RE.findall(line):
            refs.append((i, m.strip()))
        for m in LINK_RE.findall(line):
            refs.append((i, m.strip()))
    return refs


def clean(ref: str) -> str:
    """First token, no URL fragment/query. Commands with args check argv[0]."""
    ref = ref.split("#")[0].split("?")[0].strip()
    return ref.split()[0] if ref.split() else ""


def find_basename(skill: Path, name: str) -> Path | None:
    """Bare filename search inside the skill (user-project files won't match)."""
    for root, dirs, files in os.walk(skill):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        if in_skipped_subpath(Path(root), skill):
            dirs[:] = []
            continue
        if name in files:
            return Path(root) / name
    return None


def classify(ref: str, skill: Path) -> tuple[str, Path | None]:
    """-> (kind, resolved target or None).

    kinds: skip | escape | coupled | missing | ok
    """
    if (not ref or ref.startswith(SKIP_REF_PREFIXES)
            or any(s in ref for s in SKIP_REF_CONTAINS)
            or "*" in ref
            or any(c in SKIP_COMPONENTS or c.startswith("<")
                   for c in ref.split("/"))):
        return "skip", None
    if ref.startswith("skills/"):
        return "coupled", None
    if ref.startswith("../"):
        return "escape-candidate", None
    if ref.startswith(SKILL_INTERNAL_PREFIXES):
        if ref.endswith("/"):
            return "skip", None  # structural prose, nothing to load
        return "internal", skill / ref
    if re.match(r"^[A-Za-z0-9_.-]+/(references|scripts|assets|examples|evals)/",
                ref):
        return "coupled", None
    if "/" not in ref and not ref.endswith("/"):
        # Bare filename: skill-internal only if the skill actually ships it.
        # Otherwise it is a user-project or output file (package.json,
        # study.html, SPEC.md, platform.html, ...).
        found = find_basename(skill, ref)
        if found is None:
            return "skip", None
        return "internal", found
    return "skip", None


def check_skill(skill: Path) -> list[str]:
    errors: list[str] = []
    for src in scan_files(skill):
        try:
            text = src.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        rel_src = src.relative_to(REPO).as_posix()
        for line_no, raw in raw_refs(text):
            ref = clean(raw)
            kind, target = classify(ref, skill)
            if kind == "skip":
                continue
            if kind == "coupled":
                errors.append(
                    f"{rel_src}:{line_no}: repo-coupled path `{raw.strip()}` "
                    f"breaks standalone install; use a path inside the skill")
                continue
            if kind == "escape-candidate":
                key = (rel_src, ref)
                if key in DOTDOT_ALLOWLIST:
                    continue
                target = (src.parent / ref).resolve()
                try:
                    target.relative_to(skill.resolve())
                except ValueError:
                    errors.append(
                        f"{rel_src}:{line_no}: `{raw.strip()}` escapes the "
                        f"skill; vendor a copy into the skill instead")
                    continue
                if not target.exists():
                    errors.append(
                        f"{rel_src}:{line_no}: `{raw.strip()}` not found")
                continue
            # internal: must exist and stay inside the skill
            assert target is not None
            try:
                target.resolve().relative_to(skill.resolve())
            except ValueError:
                errors.append(
                    f"{rel_src}:{line_no}: `{raw.strip()}` resolves outside "
                    f"the skill")
                continue
            if not target.exists():
                errors.append(
                    f"{rel_src}:{line_no}: `{raw.strip()}` not found "
                    f"(looked for {target.relative_to(REPO)})")
    return errors


FRONTMATTER_KEY_RE = re.compile(r"^([A-Za-z0-9_-]+):\s*(\S.*)$")


def frontmatter_check(skill: Path) -> list[str]:
    """Reject an unquoted `: ` inside a frontmatter value.

    YAML reads `key: a: b` as a nested mapping and refuses the file, which makes every
    parser downstream fail on a skill that otherwise looks fine. Catching it here keeps the
    gate honest without adding a YAML dependency.
    """
    path = skill / "SKILL.md"
    rel = path.relative_to(REPO).as_posix()
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return []
    if not lines or lines[0].strip() != "---":
        return [f"{rel}: no frontmatter block"]
    errors: list[str] = []
    for i, line in enumerate(lines[1:], 2):
        if line.strip() == "---":
            break
        m = FRONTMATTER_KEY_RE.match(line)
        if not m:
            continue
        value = m.group(2).strip()
        if value[0] in "\"'|>":
            continue
        if ": " in value or value.endswith(":"):
            errors.append(
                f"{rel}:{i}: unquoted `: ` in the `{m.group(1)}` value; YAML reads "
                f"it as a nested mapping. Quote the value or drop the colon")
    return errors


def syntax_check(repo_files: list[Path]) -> list[str]:
    errors: list[str] = []
    node = shutil.which("node")
    for p in sorted(repo_files):
        rel = p.relative_to(REPO).as_posix()
        try:
            if p.suffix == ".sh" or (p.suffix == "" and p.parent.name == "scripts"):
                head = p.read_bytes()[:256]
                if p.suffix == "" and b"bash" not in head and b"sh" not in head:
                    continue
                r = subprocess.run(["bash", "-n", str(p)],
                                   capture_output=True, text=True)
                if r.returncode != 0:
                    errors.append(f"{rel}: bash -n failed: {r.stderr.strip()}")
            elif p.suffix == ".py":
                r = subprocess.run(
                    [sys.executable, "-m", "py_compile", str(p)],
                    capture_output=True, text=True)
                if r.returncode != 0:
                    errors.append(f"{rel}: py_compile failed: {r.stderr.strip()}")
            elif p.suffix in (".js", ".cjs"):
                if node is None:
                    errors.append(f"{rel}: skipped node --check (no node on PATH)")
                else:
                    r = subprocess.run(["node", "--check", str(p)],
                                       capture_output=True, text=True)
                    if r.returncode != 0:
                        errors.append(
                            f"{rel}: node --check failed: {r.stderr.strip()}")
        except OSError as e:
            errors.append(f"{rel}: could not check: {e}")
    return errors


def solo_install_check(skill: Path) -> list[str]:
    """Copy the skill alone to a temp dir; every internal ref must resolve."""
    errors: list[str] = []
    rel_skill = skill.relative_to(REPO).as_posix()
    with tempfile.TemporaryDirectory(prefix="skill-solo-") as tmp:
        dest = Path(tmp) / skill.name
        shutil.copytree(skill, dest, ignore=shutil.ignore_patterns(
            "__pycache__", ".pytest_cache", ".git"))
        # Re-run the same reference check with repo root remapped to the copy:
        # any ref that resolved inside the original skill must resolve inside
        # the copy too. classify() targets are derived from `skill`, so mirror
        # by checking existence of the same relative paths under dest.
        for src in scan_files(skill):
            try:
                text = src.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            rel_src = src.relative_to(skill)
            for line_no, raw in raw_refs(text):
                ref = clean(raw)
                kind, target = classify(ref, skill)
                if kind != "internal" or target is None:
                    continue
                solo_target = dest / target.relative_to(skill)
                if not solo_target.exists():
                    errors.append(
                        f"{rel_skill}: solo install missing `{ref.strip()}` "
                        f"(referenced by {rel_src}:{line_no})")
    return errors


def body_after_header(path: Path) -> bytes:
    """The script without its leading comment block, which names its source."""
    lines = path.read_bytes().splitlines(keepends=True)
    i = 0
    while i < len(lines) and lines[i].lstrip().startswith(b"#"):
        i += 1
    return b"".join(lines[i:])


def vendored_contract_body(path: Path) -> bytes:
    """The shared body of a vendored contract file.

    `issue-publishing.md` copies open with an HTML comment naming their
    source skill, then a blank line. Neither part of the provenance is the
    contract body, so both are dropped before the comparison.
    """
    lines = path.read_bytes().splitlines(keepends=True)
    i = 0
    if i < len(lines) and lines[i].lstrip().startswith(b"<!--") and b"-->" in lines[i]:
        i += 1
        if i < len(lines) and lines[i].strip() == b"":
            i += 1
    return b"".join(lines[i:])


def spec_format_body(path: Path) -> bytes:
    """The shared body of a vendored spec-format copy.

    A spec-format copy may open with its own title and intro, but the shared
    body starts at its first `## ` heading.
    """
    lines = path.read_bytes().splitlines(keepends=True)
    for i, line in enumerate(lines):
        if line.startswith(b"## "):
            return b"".join(lines[i:])
    return b"".join(lines)


def vendored_copies_check(repo_files: list[Path],
                          reference_files: list[Path] | None = None) -> list[str]:
    """A script shipped under two skills must be the same script.

    Vendoring by copy is the repo rule, so the copies drift on the first bug fix
    and the behaviour then depends on which skill happened to be installed. The
    leading comment block may differ: a vendored copy names its source there.

    The same rule applies to the contract and spec-format
    reference copies: `issue-publishing.md` drops its provenance comment,
    `spec-format.md` drops everything before its first `## ` heading.
    """
    if reference_files is None:
        reference_files = repo_files
    groups: dict[str, list[Path]] = {}
    for p in repo_files:
        if p.parent.name == "scripts":
            groups.setdefault(p.name, []).append(p)
    errors = []
    for name, paths in sorted(groups.items()):
        if len(paths) < 2:
            continue
        if len({body_after_header(p) for p in paths}) > 1:
            listing = ", ".join(p.relative_to(REPO).as_posix() for p in paths)
            errors.append(f"vendored `{name}` copies differ: {listing}")
    # Second grouping: the publishing contract and the spec-format template
    # vendored into each skill's references/. Copies carry provenance or a
    # title there that must not count as drift.
    ref_extractors = {
        "issue-publishing.md": vendored_contract_body,
        "spec-format.md": spec_format_body,
    }
    references: dict[str, list[Path]] = {}
    for p in reference_files:
        if p.parent.name == "references" and p.name in ref_extractors:
            references.setdefault(p.name, []).append(p)
    for name, paths in sorted(references.items()):
        if len(paths) < 2:
            continue
        if len({ref_extractors[name](p) for p in paths}) > 1:
            listing = ", ".join(p.relative_to(REPO).as_posix() for p in paths)
            errors.append(f"vendored `{name}` copies differ: {listing}")
    return errors


REQUIRED_SCRIPT_COPIES: dict[str, tuple[str, ...]] = {
    "scripts/cleanup_worktree.py": (
        "skills/ship/branch-cleanup/scripts/cleanup_worktree.py",
    ),
    "scripts/test_cleanup_worktree.py": (
        "skills/ship/branch-cleanup/scripts/test_cleanup_worktree.py",
    ),
    "scripts/markers.py": (
        "skills/plan/pack-to-issues/scripts/markers.py",
        "skills/define/intent-to-scopes/scripts/markers.py",
    ),
}


def required_script_copies_check() -> list[str]:
    """Each declared script copy exists and matches its sibling copies."""
    errors = []
    for label, rels in sorted(REQUIRED_SCRIPT_COPIES.items()):
        for rel in rels:
            if not (REPO / rel).exists():
                errors.append(f"required script copy missing: {rel}")
        present = [REPO / rel for rel in rels if (REPO / rel).exists()]
        if len({body_after_header(p) for p in present}) > 1:
            errors.append(
                f"required script copies differ ({label}): {', '.join(rels)}")
    return errors


# Connected-skill routes (point 7). A route names another skill in prose,
# never by a file path into that skill, and carries a not-installed fallback
# in the same section. A route entry names one or more target skills. Every
# target in the entry must appear in the section. One fallback sentence must
# cover the entry: a sentence that says a target is not installed and names
# that target. A skill name in a `## Next skill` section is a backticked
# token. The validity sweep checks every such token against the roster after
# stripping a trailing `@version`, lowercasing, and mapping `_` to `-`.
# `scripts/test_validate_skills.sh`
# proves each check can fail.
NEXT_SKILL_HEADING = "## Next skill"
RETURN_ROUTE_TARGETS = ("master-plan", "project-roadmap")
REQUIRED_ROUTES: dict[str, tuple[tuple[str, ...], ...]] = {
    "capture": (("project-roadmap",),),
    "executing-plans": (RETURN_ROUTE_TARGETS,),
    "finish-branch": (("project-roadmap",),),
    "grill-to-spec": (RETURN_ROUTE_TARGETS,),
    "idea-refine": (("project-roadmap",),),
    "master-plan": (("pack-to-issues",),),
    "release": (("project-roadmap",),),
    "research-and-report": (("project-roadmap",),),
    "retrospective": (("project-roadmap",),),
    "ship": (("project-roadmap",),),
    "spec-from-issue": (RETURN_ROUTE_TARGETS,),
    "spec-to-issue": (RETURN_ROUTE_TARGETS,),
    "subagent-driven-development": (RETURN_ROUTE_TARGETS,),
    "triage": (("project-roadmap",),),
    "writing-plans": (RETURN_ROUTE_TARGETS,),
}
# The pack-to-issues route to master-plan sits at its entry gate, not in its
# Next skill section, so the check searches the whole SKILL.md for it.
ROUTE_ANYWHERE: dict[str, tuple[tuple[str, ...], ...]] = {
    "pack-to-issues": (("master-plan",),),
}
SKILL_TOKEN_RE = re.compile(r"[a-z][a-z0-9-]*")


def _next_skill_lines(text: str) -> list[tuple[int, str]]:
    """Lines of the `## Next skill` section with their line numbers."""
    out: list[tuple[int, str]] = []
    in_section = False
    for i, line in enumerate(text.splitlines(), 1):
        if line.strip() == NEXT_SKILL_HEADING:
            in_section = True
            continue
        if in_section and line.startswith("## "):
            break
        if in_section:
            out.append((i, line))
    return out


def _route_token_present(text: str, target: str) -> bool:
    return re.search(
        rf"(?<![A-Za-z0-9-]){re.escape(target)}(?![A-Za-z0-9-])", text) is not None


def _route_fallback_present(text: str, targets: tuple[str, ...]) -> bool:
    """True when one sentence names a target as not installed."""
    flat = " ".join(text.split())
    for chunk in re.split(r"(?<=[.!?])\s+", flat):
        if "not installed" not in chunk:
            continue
        if any(_route_token_present(chunk, target) for target in targets):
            return True
    return False


def _next_skill_token(token: str) -> str | None:
    """Normalised roster token for a backticked token, or None to skip it."""
    base = token.strip()
    versioned = False
    if "@" in base:
        base, suffix = base.split("@", 1)
        if not re.fullmatch(r"v?[0-9]+(?:\.[0-9]+)*", suffix):
            return None
        versioned = True
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", base):
        return None
    if base.endswith(("-", "_")):
        return None
    if not (versioned or SKILL_TOKEN_RE.fullmatch(base)
            or "-" in base or "_" in base):
        return None
    return base.lower().replace("_", "-")


def routing_check(skill: Path, roster: set[str]) -> list[str]:
    """Fail on a missing required route, a missing fallback, or a bad target."""
    path = skill / "SKILL.md"
    rel = path.relative_to(REPO).as_posix()
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return []
    errors: list[str] = []
    name = skill.name
    section_lines = _next_skill_lines(text)
    section_text = "\n".join(line for _, line in section_lines)
    for line_no, line in section_lines:
        for token in BACKTICK_RE.findall(line):
            normalised = _next_skill_token(token)
            if normalised is None:
                continue
            if normalised not in roster:
                errors.append(
                    f"{rel}:{line_no}: Next skill names `{normalised}`, which is "
                    f"not a skill in the roster")
    if NEXT_SKILL_HEADING not in text:
        for targets in REQUIRED_ROUTES.get(name, ()):
            errors.append(
                f"{rel}: required route `{name}` -> `{targets[0]}` has no "
                f"{NEXT_SKILL_HEADING} section")
    else:
        for targets in REQUIRED_ROUTES.get(name, ()):
            for target in targets:
                if target not in roster:
                    errors.append(
                        f"{rel}: required route `{name}` -> `{target}` names "
                        f"a skill outside the roster")
                elif not _route_token_present(section_text, target):
                    errors.append(
                        f"{rel}: required route `{name}` -> `{target}` missing "
                        f"from {NEXT_SKILL_HEADING}")
            if not _route_fallback_present(section_text, targets):
                errors.append(
                    f"{rel}: required route `{name}` -> `{targets[0]}` has no "
                    f"not-installed fallback sentence in {NEXT_SKILL_HEADING}")
    for targets in ROUTE_ANYWHERE.get(name, ()):
        for target in targets:
            if target not in roster:
                errors.append(
                    f"{rel}: required route `{name}` -> `{target}` names "
                    f"a skill outside the roster")
            elif not _route_token_present(text, target):
                errors.append(
                    f"{rel}: required route `{name}` -> `{target}` missing "
                    f"from SKILL.md")
        if not _route_fallback_present(text, targets):
            errors.append(
                f"{rel}: required route `{name}` -> `{targets[0]}` has no "
                f"not-installed fallback sentence in SKILL.md")
    return errors


# Behaviour contracts (point 5). Each needle is a command, a path template,
# or a file name — the load-bearing tokens, not whole sentences — so a prose
# rewrite may reword around them but may not silently lose them. Source:
# session 01a26077 (2026-12-10), where a plan template sent progress.md into
# the sealed plan dir, a hand-rolled hc/pi dispatch dropped the implementer
# report/stream files, and no agent:build claim was made before building.
# `required`: skill name -> file (relative to the skill) -> substrings that
# must be present. `qualified_progress_files`: every line naming
# progress.md must also name the sdd scratch dir on the same line, so a bare
# `progress.md` can never again resolve to the plan directory by default.
CONTRACTS: dict[str, dict[str, list[str]]] = {
    "writing-plans": {
        "SKILL.md": [
            "$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)/progress.md",
            "never in this plan directory",
            "Never write execution state into the plan directory",
            "cd \"$(git rev-parse --show-toplevel)\"",
            "absolute checkout path",
            "artefact plan create",
            "artefact plan check",
            "artefact plan seal",
            "artefact format --kind plan-index --target file",
            "same form for `plan-task`",
            "print the resolved repo before the first write",
            "each created issue number",
            "gh issue delete --yes",
            "never `gh issue close`",
            "no test can reach the behaviour",
            "plan-sealed",
            "agent:build",
            "lands in neither as planned work",
            "**Acceptance:**",
            "criterion no task cites",
            "**Derived criteria:**",
            "a floor, not a ceiling",
        ],
    },
    "test-plan": {
        "SKILL.md": [
            "Derived criteria",
            "no derived-criteria line",
        ],
    },
    "spec-to-issue": {
        "SKILL.md": [
            "### 7. Record the triage decision",
            "<!-- triage: route=human:approve | reject=- -->",
            "uvx --from chewcw-work-queue@latest work-queue comment --issue <n> --body-file <file> --marker triage --dry-run",
            "uvx --from chewcw-work-queue@latest work-queue kind --issue <n> --to kind:<value>",
            "uvx --from chewcw-work-queue@latest work-queue priority --issue <n> --to priority:<value>",
            "priority undecided",
            "uvx --from chewcw-work-queue@latest work-queue url --issue <n>",
            "uvx --from chewcw-artefact@latest artefact format --kind spec --target issue",
            "`work_queue_version` from `uvx --from chewcw-work-queue@latest work-queue --version`",
            "record-out-of-scope --spec <file>",
            "through the `capture` skill",
            "no `## Success Criteria` heading",
        ],
    },
    "git-worktrees": {
        "SKILL.md": [
            "No link to them is created",
        ],
    },
    "finish-branch": {
        "SKILL.md": [
            "Include that version in your report",
            "git diff --shortstat <base-branch>..<feature-branch>",
            "Branch size:",
            "branch-cleanup",
            "drift_result",
            "artefact spec drift",
        ],
    },
    "branch-cleanup": {
        "SKILL.md": [
            "scripts/cleanup_worktree.py",
            "scripts/test_cleanup_worktree.py",
            "--delete-branch",
            "--keep-worktree",
            "--branch",
            "uncommitted branch content",
            "conflict outside the ai dirs",
            "git worktree remove",
            "deleted (squashed as",
            "deleted (same tree as",
            "8 | uncleared artefacts",
            "`uncleared`",
            "work-queue wait --pr",
            "work-queue close",
            "Revert. Triage cause. Do not clean up the branch.",
        ],
    },
    "ship": {
        "SKILL.md": [
            "branch_size",
            "drift_result",
            "merge_strategy",
            "references/pr-format.md",
            "scripts/verify_release.py",
            "scripts/test_verify_release.py",
            "references/release-contract.md",
            "tag_prefix",
            "version_file_pattern",
            "release_command",
            "UNKNOWN",
            "proof require --plan <plan-dir> --spec <spec-file>",
        ],
        "references/pr-format.md": [
            "## What",
            "## Why",
            "## Closes",
            "## How",
            "## Merge",
            "## Tests",
            "## Review",
            "## Spec and plan",
            "## Version",
            "## Deviations",
            "## Evidence",
            "Preferred merge strategy:",
            "revision",
            "gate",
            "seal",
            "pushed",
            "published",
            "RED",
            "GREEN",
            "One line per criterion",
        ],
    },
    "subagent-driven-development": {
        "SKILL.md": [
            "## Claim first",
            "no which-plan ask",
            "Claim: #<n> at agent:build",
            "uvx --from chewcw-work-queue@latest work-queue claim --stage agent:build --issue <n>",
            "replaces only the part the user named",
            "<scratch-dir>/progress.md",
            "task-N-report.md",
            "task-N-stream.md",
            "does not replace the report file or the stream file",
            "same dispatch shape",
            "long first prompt",
            "run the plan facts step from",
            "Without `executing-plans`",
            "git ls-remote --tags origin",
            "Record one ledger line for it",
            "Amend a mechanical",
            "Stop on a semantic one",
            "uvx --from chewcw-artefact@latest artefact plan progress",
            "uvx --from chewcw-artefact@latest artefact plan verify",
            "uvx --from chewcw-artefact@latest artefact review freeze",
        ],
        "implementer-prompt.md": [
            "Write your full report to [REPORT_FILE] in the plan's scratch dir",
            "including any directory you did not create",
            "git status --short",
            "git show --stat HEAD",
            "names the timeout value for this task",
            "report the blocked command and stop",
            "Never report the full suite green after a timeout",
            "unless an exception covers it",
            "before writing new code",
        ],
        "task-reviewer-prompt.md": [
            "kept under a named exception",
        ],
    },
    "executing-plans": {
        "SKILL.md": [
            "uvx --from chewcw-work-queue@latest work-queue claim --stage agent:build --issue <n>",
            "$(uvx --from chewcw-ai-path@latest ai-path sdd --name <plan-name>)/progress.md",
            "Never create `progress.md` in the plan directory",
            "### Plan facts",
            "git ls-remote --tags origin",
            "pypi.org/pypi/",
            "Record one ledger line",
            "Never retag",
            "Never delete or move it",
            "no reviewer can be dispatched",
            "uvx --from chewcw-artefact@latest artefact plan progress",
            "uvx --from chewcw-artefact@latest artefact plan verify",
            "report the blocked command and stop",
            "Never report the full suite green after a timeout",
            "unless an exception covers it",
        ],
    },
    "intent-to-scopes": {
        "SKILL.md": [
            "as a child of the epic",
            "work-queue link --issue <blocked> --blocked-by <blocker>",
            "Tracked as sub-issues of this epic",
            "include that version in your report",
            "uvx --from chewcw-artefact@latest artefact format --kind intent --target file",
            "uvx --from chewcw-artefact@latest artefact format --kind intent --target issue --from-file <intent-file>",
            "uvx --from chewcw-artefact@latest artefact format --kind slice --target issue",
            "uvx --from chewcw-artefact@latest artefact format --kind intent-epic --target issue",
            "name the source shape",
            "FIT VERDICT:",
            "three counts",
            "skips the interview",
            "only for a vague input with no source doc",
            "already split epic",
            "Count is a result, not a quota",
            "Create one parent with `kind:epic` and no queue label",
            "one verdict per piece",
            "source record on the parent",
            "bounded today",
            "fit verdict at intake",
            "named tool is a plan decision",
            "Delegation is not an answer",
            "report carries this took line",
        ],
    },
    "triage": {
        "SKILL.md": [
            "child of one umbrella parent",
            "child of the retro parent",
            "uvx --from chewcw-work-queue@latest work-queue url --issue <n>",
            "`work_queue_version` from `uvx --from chewcw-work-queue@latest work-queue --version`",
            "parked draft changes the report",
            "Ask the light scope questions in the brief",
            "checked any parked draft",
        ],
        "references/routes.md": [
            "decision comment",
            "uvx --from chewcw-work-queue@latest work-queue move --issue <n> --to agent:spec",
        ],
    },
    "capture": {
        "SKILL.md": [
            "child of the review parent",
            "include that version in your report",
        ],
    },
    "code-review": {
        "SKILL.md": [
            "child of the review parent",
            "no reviewer can be dispatched",
            "include that version in your report",
        ],
        "references/review-playbook.md": [
            "uvx --from chewcw-artefact@latest artefact review freeze",
            "uvx --from chewcw-artefact@latest artefact review check-ledger",
            "uvx --from chewcw-artefact@latest artefact review settle",
            "uvx --from chewcw-artefact@latest artefact review status",
            "unjustified new comment",
        ],
    },
    "no-comments": {
        "SKILL.md": [
            "no subagent can be dispatched",
        ],
    },
    "verify-completion": {
        "SKILL.md": [
            "Scan added comments",
            "undisposed hit blocks",
            "proof run --spec <spec-file>",
        ],
    },
    "retrospective": {
        "SKILL.md": [
            "child of the retro parent",
            "uvx --from chewcw-artefact@latest artefact format --kind retro-incident --target file",
            "uvx --from chewcw-artefact@latest artefact format --kind retro-cycle --target file",
        ],
    },
    "spec-from-issue": {
        "SKILL.md": [
            "uvx --from chewcw-work-queue@latest work-queue url --issue <n>",
            "`work_queue_version` from `uvx --from chewcw-work-queue@latest work-queue --version`",
            "uvx --from chewcw-artefact@latest artefact format --kind spec --target file",
            "post the decision comment",
            "resume order",
            "picks the chat ask",
            "skill-msg render spec-from-issue-park-question",
        ],
        "references/gate.md": [
            "yes or change question",
            "decision comment",
            "uvx --from chewcw-work-queue@latest work-queue move --issue <n> --to agent:spec",
            "next unused number",
            "Silence keeps the park",
            "same park block in chat",
            "record-out-of-scope --spec <spec-file>",
            "through the `capture` skill",
            "Every functional claim carries a Success Criteria bullet",
            "Every item bullet in User Stories",
        ],
    },
    "spec-revalidate": {
        "SKILL.md": ["uvx --from chewcw-artefact@latest artefact spec drift", "uvx --from chewcw-artefact@latest artefact format --kind spec --check"],
        "references/drift-check.md": ["uvx --from chewcw-artefact@latest artefact spec drift"],
    },
    "security-review": {
        "SKILL.md": [
            "uvx --from chewcw-artefact@latest artefact review freeze",
            "include that version in your report",
        ],
    },
    "dual-blind-review": {
        "SKILL.md": ["uvx --from chewcw-artefact@latest artefact review freeze", "uvx --from chewcw-artefact@latest artefact review check-ledger"],
    },
    "architect": {
        "SKILL.md": [
            "uvx --from chewcw-ai-path@latest ai-path brainstorm",
        ],
    },
    "arena": {
        "SKILL.md": [
            "uvx --from chewcw-ai-path@latest ai-path evidence",
            "uvx --from chewcw-artefact@latest artefact proof run",
        ],
    },
    "grill-to-spec": {
        "SKILL.md": [
            "uvx --from chewcw-artefact@latest artefact format --kind spec --target file",
            "include that version in your report",
        ],
        "references/gate.md": [
            "record-out-of-scope --spec <spec-file>",
            "through the `capture` skill",
            "Every functional claim carries a Success Criteria bullet",
            "Every item bullet in User Stories",
        ],
        "references/spec-format.md": [
            "Only item sections carry IDs",
            "- US-<n>: As an <actor>",
            "- DEC-<n>: <decision in one line>",
            "- SM-<n>: <seam in one line>",
            "- TD-<n>: <testing decision in one line>",
            "Every bullet carries an OOS ID first",
            "- OOS-1: Nothing is excluded.",
        ],
    },
    "test-driven-development": {
        "SKILL.md": [
            "uvx --from chewcw-artefact@latest artefact format --kind inline --target file",
            "uvx --from chewcw-artefact@latest artefact format --kind gate --target issue",
            "report the blocked command and stop",
            "Never report the full suite green after a timeout",
        ],
        "references/entry-gate.md": [
            "uvx --from chewcw-artefact@latest artefact format --kind gate --target issue",
            "uvx --from chewcw-artefact@latest artefact format --kind inbox --target file --body-only",
        ],
    },
    "release": {
        "SKILL.md": [
            "uvx --from chewcw-artefact@latest artefact format --kind release-notes --target file",
        ],
    },
    "demo-evidence": {
        "SKILL.md": [
            "uvx --from chewcw-artefact@latest artefact format --kind evidence-summary --target file",
        ],
    },
    "documentation-and-adrs": {
        "SKILL.md": [
            "uvx --from chewcw-artefact@latest artefact format --kind adr --target file",
        ],
    },
    "master-plan": {
        "SKILL.md": [
            "uvx --from chewcw-artefact@latest artefact format --kind pack-index --target file",
        ],
    },
    "pack-to-issues": {
        "SKILL.md": [
            "as a child of the epic",
        ],
    },
    "glossary": {
        "SKILL.md": [
            "uvx --from chewcw-artefact@latest artefact format --kind glossary --target file",
        ],
    },
    "study-codebase": {
        "SKILL.md": [
            "uvx --from chewcw-artefact@latest artefact format --kind study-doc --target file",
        ],
    },
}

FORBIDDEN: dict[str, dict[str, list[str]]] = {
    "finish-branch": {
        "SKILL.md": [
            "cleanup_worktree.py",
            "--keep-worktree",
            "--delete-branch",
            "work-queue close",
            "Step 6",
        ],
    },
    "ship": {
        "SKILL.md": [
            "cleanup_worktree.py",
            "--keep-worktree",
            "--delete-branch",
            "work-queue close",
            "artefact spec drift",
            "git diff --shortstat <base-branch>..HEAD",
        ],
    },
    "intent-to-scopes": {
        "SKILL.md": [
            "the whole intent file, verbatim, frontmatter included",
            "## Intent revision <N>",
        ],
    },
}

MESSAGE_CALLS: dict[str, dict[str, list[str]]] = {
    "architect": {"SKILL.md": ["architect-close"]}, "arena": {"SKILL.md": ["arena-close"]},
    "executing-plans": {"SKILL.md": ["executing-plans-isolation", "executing-plans-isolation-protected", "executing-plans-isolated-line"]},
    "git-worktrees": {"SKILL.md": ["git-worktrees-workspace-on-branch", "git-worktrees-workspace-detached"]},
    "test-driven-development": {
        "SKILL.md": ["test-driven-development-entry-gate", "test-driven-development-gate-receipt"],
        "references/entry-gate.md": ["test-driven-development-entry-gate", "test-driven-development-gate-receipt"],
    },
    "grill-to-spec": {"SKILL.md": ["grill-to-spec-design-question", "grill-to-spec-spec-gate", "grill-to-spec-design-closed"]},
    "intent-to-scopes": {"SKILL.md": ["intent-to-scopes-design-question", "intent-to-scopes-slice-set", "intent-to-scopes-publish-report"]},
    "spec-from-issue": {"SKILL.md": ["spec-from-issue-report", "spec-from-issue-park-question"]}, "spec-to-issue": {"SKILL.md": ["spec-to-issue-report"]},
    "capture": {"SKILL.md": ["capture-issue-body"]},
    "triage": {
        "SKILL.md": ["triage-brief", "triage-issue-body", "triage-marker-comment", "triage-report"],
        "references/routes.md": ["triage-question-body", "triage-needs-info", "triage-marker-comment", "triage-close-comment"],
    },
    "code-review": {"references/review-playbook.md": ["code-review-finding"]},
    "dual-blind-review": {"SKILL.md": ["dual-blind-review-judge-report", "dual-blind-review-verdict"]},
    "security-review": {"SKILL.md": ["security-review-threat-model", "security-review-finding"]},
    "verify-completion": {"SKILL.md": ["verify-completion-report"]}, "demo-evidence": {"SKILL.md": ["demo-evidence-report"]},
    "finish-branch": {"SKILL.md": ["finish-branch-tests-failing", "finish-branch-discard", "finish-branch-keep", "finish-branch-summary"]},
    "ship": {"SKILL.md": ["pr-body"]},
}

CHAIN_CALLS = {"finish-branch": {
    "SKILL.md": [
        "skill-msg chain start",
        "skill-msg chain answer",
        "skill-msg chain next",
        "<skill-directory>/assets/chain-q4.json",
        "<skill-directory>/assets/chain-q4-detached.json",
    ],
    "assets/chain-q4.json": ['"finish-branch-q4"'],
    "assets/chain-q4-detached.json": ['"finish-branch-q4-detached"'],
}}

MESSAGE_NOTE = (
    "Run it with `uvx --from chewcw-skill-msg@latest skill-msg render <type>`. "
    "If that run fails, stop and report."
)


BANNED_IDENTITY_PHRASES = [
    "receiving team",
    "another team and their agent",
    "dev team",
    "partner team",
    "contractor",
    "without interviewing you",
    "build the work yourself",
]
AUDIT_SUFFIXES = {".md", ".py", ".sh", ".json", ".html", ".js", ".cjs", ".ts"}


def identity_phrase_check(skill: Path) -> list[str]:
    """Fail when master-plan names a builder by team identity."""
    if skill.name != "master-plan":
        return []
    errors: list[str] = []
    for path in sorted(skill.rglob("*")):
        if not path.is_file() or path.suffix not in AUDIT_SUFFIXES:
            continue
        if "__pycache__" in path.parts:
            continue
        rel = path.relative_to(REPO).as_posix()
        text = path.read_text(encoding="utf-8", errors="ignore").lower()
        for phrase in BANNED_IDENTITY_PHRASES:
            pattern = r"\s+".join(re.escape(word) for word in phrase.split())
            for match in re.finditer(pattern, text):
                line_no = text.count("\n", 0, match.start()) + 1
                errors.append(
                    f"{rel}:{line_no}: banned identity phrase `{phrase}`; "
                    f"master-plan runs from the planning need alone")
    return errors


def message_check(skill: Path) -> list[str]:
    """Fail when a template call, failure sentence, or removed command drifts."""
    errors: list[str] = []
    name = skill.name
    for rel, types in MESSAGE_CALLS.get(name, {}).items():
        path = skill / rel
        rel_path = path.relative_to(REPO).as_posix()
        if not path.exists():
            errors.append(f"{rel_path}: message contract file missing")
            continue
        text = path.read_text(encoding="utf-8")
        for template in types:
            needle = f"skill-msg render {template}"
            if not re.search(re.escape(needle) + r"(?![A-Za-z0-9-])", text):
                errors.append(f"{rel_path}: message contract lost `{needle}`")
    for rel, needles in CHAIN_CALLS.get(name, {}).items():
        path = skill / rel
        rel_path = path.relative_to(REPO).as_posix()
        if not path.exists():
            errors.append(f"{rel_path}: message contract file missing")
            continue
        text = path.read_text(encoding="utf-8")
        for needle in needles:
            if not re.search(re.escape(needle) + r"(?![A-Za-z0-9-])", text):
                errors.append(f"{rel_path}: message contract lost `{needle}`")
    if name in MESSAGE_CALLS:
        path = skill / "SKILL.md"
        rel_path = path.relative_to(REPO).as_posix()
        if not path.exists():
            errors.append(f"{rel_path}: message contract file missing")
        else:
            text = " ".join(path.read_text(encoding="utf-8").split())
            if " ".join(MESSAGE_NOTE.split()) not in text:
                errors.append(
                    f"{rel_path}: message contract lost failure sentence "
                    f"`{MESSAGE_NOTE}`")
    for path in sorted(scan_files(skill)):
        if path.suffix != ".md":
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for removed in ("skill-msg question", "skill-msg report"):
            if removed in text:
                errors.append(
                    f"{path.relative_to(REPO).as_posix()}: removed command "
                    f"`{removed}`; use `uvx --from chewcw-skill-msg@latest skill-msg render <type>`")
    return errors

QUALIFIED_PROGRESS_FILES: dict[str, list[str]] = {
    "writing-plans": ["SKILL.md"],
    "subagent-driven-development": ["SKILL.md"],
    "executing-plans": ["SKILL.md"],
}


def contract_check(skill: Path) -> list[str]:
    """Fail when a behaviour contract token disappears from a skill's prose."""
    name = skill.name
    specs = CONTRACTS.get(name)
    qualified = QUALIFIED_PROGRESS_FILES.get(name, [])
    if not specs and not qualified:
        return []
    errors: list[str] = []
    texts: dict[str, str] = {}
    for rel, needles in (specs or {}).items():
        path = skill / rel
        rel_path = path.relative_to(REPO).as_posix()
        if not path.exists():
            errors.append(f"{rel_path}: contract file missing")
            continue
        texts[rel] = path.read_text(encoding="utf-8")
        for needle in needles:
            if needle not in texts[rel]:
                errors.append(
                    f"{rel_path}: behaviour contract lost `{needle}`; "
                    f"restore it or remove it from CONTRACTS in "
                    f"scripts/validate_skills.py if the contract changed")
    for rel, tokens in FORBIDDEN.get(name, {}).items():
        path = skill / rel
        if not path.exists():
            continue
        text = texts.get(rel)
        if text is None:
            text = path.read_text(encoding="utf-8")
        rel_path = path.relative_to(REPO).as_posix()
        for token in tokens:
            if token in text:
                errors.append(
                    f"{rel_path}: forbidden token `{token}`; "
                    f"this skill does not own it")
    for rel in qualified:
        text = texts.get(rel)
        if text is None:
            path = skill / rel
            if not path.exists():
                continue
            text = path.read_text(encoding="utf-8")
        rel_path = (skill / rel).relative_to(REPO).as_posix()
        for i, line in enumerate(text.splitlines(), 1):
            if "progress.md" in line and "sdd" not in line.lower() \
                    and "scratch" not in line.lower():
                errors.append(
                    f"{rel_path}:{i}: bare `progress.md` with no sdd/scratch "
                    f"qualifier on the line; name "
                    f"`$(ai-path sdd --name <plan-name>)/progress.md` instead")
    return errors


# STE prose check (point 6). A skill file is a prompt: a semicolon or a 30-word
# sentence is a parse hazard, not a style opinion. The linter lives in the
# ste-lint tool at dev-tools/ste-lint/ (provenance in its README).
# Baseline = the hard count a file may not exceed. Entries freeze today's debt
# in the stages that are not cleaned yet, so a file can only improve. A cleaned
# file has no entry, which means zero.
STE_SKIP_PARTS = ("/evals/", "/examples/")
STE_BASELINE: dict[str, int] = {
    "skills/intake/capture/SKILL.md": 7,
    "skills/intake/triage/SKILL.md": 11,
    "skills/intake/triage/references/routes.md": 6,
    "skills/knowledge/documentation-and-adrs/SKILL.md": 5,
    "skills/knowledge/study-codebase/SKILL.md": 78,
    "skills/knowledge/study-codebase/references/citation-format.md": 4,
    "skills/knowledge/study-codebase/references/recon-cheatsheet.md": 11,
    "skills/knowledge/study-codebase/references/section-templates.md": 21,
    "skills/meta/author-skill/SKILL.md": 6,
    "skills/meta/author-skill/references/evals-format.md": 1,
    "skills/meta/author-skill/references/loop-rules.md": 10,
    "skills/meta/author-skill/references/subagent-briefs.md": 4,
    "skills/meta/author-skill/scripts/README.md": 1,
    "skills/output/design-mockups/SKILL.md": 16,
    "skills/output/design-mockups/references/design-principles.md": 7,
    "skills/output/markdown-report-reader/SKILL.md": 23,
    "skills/output/prototype/SKILL.md": 16,
    "skills/output/prototype/references/tokens.md": 4,
    "skills/writing/asd-ste100/README.md": 21,
    "skills/writing/asd-ste100/SKILL.md": 40,
    "skills/writing/asd-ste100/references/writing-rules.md": 9,
    "skills/writing/clear-writing/SKILL.md": 4,
    "skills/writing/unslop/SKILL.md": 9,
}


def load_ste_linter():
    """Import the ste-lint tool module, or None when the helper is missing."""
    import importlib
    tool_dir = REPO / "dev-tools" / "ste-lint"
    if not (tool_dir / "ste_lint" / "cli.py").exists():
        return None
    sys.path.insert(0, str(tool_dir))
    return importlib.import_module("ste_lint.cli")


STE_LINT = load_ste_linter()


def load_format_kinds():
    """Import artefact format kind definitions, or None when missing."""
    import importlib
    tool_dir = REPO / "dev-tools" / "artefact"
    if not (tool_dir / "artefact" / "format.py").exists():
        return None
    if str(tool_dir) not in sys.path:
        sys.path.insert(0, str(tool_dir))
    try:
        mod = importlib.import_module("artefact.format")
    except Exception:
        return None
    return mod.KINDS


FORMAT_KINDS = load_format_kinds()


def ste_check(skill: Path) -> list[str]:
    """Fail when a skill's prose exceeds its STE baseline."""
    if STE_LINT is None:
        return []
    errors: list[str] = []
    for path in sorted(scan_files(skill)):
        if path.suffix != ".md":
            continue
        rel = path.relative_to(REPO).as_posix()
        if any(part in rel for part in STE_SKIP_PARTS):
            continue
        findings, _ = STE_LINT.lint(path.read_text(encoding="utf-8"),
                                    filename=rel)
        hard = [f for f in findings if f["level"] == "advisory-free"]
        allowed = STE_BASELINE.get(rel, 0)
        if len(hard) > allowed:
            first = hard[0]
            errors.append(
                f"{rel}:{first['line']}: {len(hard)} hard STE violations, "
                f"baseline {allowed}; first is {first['rule']}: "
                f"{first['message']}")
        elif len(hard) < allowed:
            errors.append(
                f"{rel}: baseline {allowed} is stale, the file now has "
                f"{len(hard)}; lower it to {len(hard)} or delete the line")
    return errors


# A directory is printed only for a kind that is a tree by nature: a plan
# directory with its seal, the per-plan scratch dir, an evidence bundle. Every
# other kind is stored and read through put, get and list.
INTERP_ALLOWED = frozenset({"plans", "sdd", "evidence", "brainstorm"})

# No file is carrying a flat-kind interpolation any more. The dict stays empty
# so a new one fails the gate immediately.
INTERP_BASELINE: dict[str, int] = {
}

INTERP_RE = re.compile(r"\$\(ai-path ([a-z][a-z-]*)\)")


def interp_check(skill: Path) -> list[str]:
    """Fail when a flat kind is resolved to a directory instead of stored."""
    errors: list[str] = []
    for path in sorted(scan_files(skill)):
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        rel = path.relative_to(REPO).as_posix()
        hits = [m for m in INTERP_RE.finditer(text)
                if m.group(1) not in INTERP_ALLOWED]
        allowed = INTERP_BASELINE.get(rel, 0)
        if len(hits) > allowed:
            line_no = text.count("\n", 0, hits[0].start()) + 1
            errors.append(
                f"{rel}:{line_no}: {len(hits)} flat-kind interpolations, "
                f"baseline {allowed}; first is $(ai-path {hits[0].group(1)}); "
                f"use ai-path put, get or list")
        elif len(hits) < allowed:
            errors.append(
                f"{rel}: baseline {allowed} is stale, the file now has "
                f"{len(hits)}; lower it to {len(hits)} or delete the line")
    return errors


# Unmarked option sets allowed per file, as an equality like STE_BASELINE.
DEFAULT_BASELINE: dict[str, int] = {
}

OPTION_RES = (
    re.compile(r"^\s*[-*]\s+\*\*[A-Za-z0-9]+\.\*\*"),
    re.compile(r"^\s*\*\*Option\s+[A-Za-z0-9]+"),
    re.compile(r"^\s*\*\*[0-9]+\."),
)
DEFAULT_MARKER_RE = re.compile(r"\[default\]")


def default_check(skill: Path) -> list[str]:
    """Fail when an option set has zero or many default markers."""
    path = skill / "SKILL.md"
    if not path.exists():
        return []
    rel = path.relative_to(REPO).as_posix()
    lines = path.read_text(encoding="utf-8").splitlines()

    option_lines: list[tuple[int, str]] = []
    for i, line in enumerate(lines, 1):
        if any(rx.match(line) for rx in OPTION_RES):
            option_lines.append((i, line))

    sets: list[list[tuple[int, str]]] = []
    current: list[tuple[int, str]] = []
    for item in option_lines:
        if not current or item[0] - current[-1][0] <= 3:
            current.append(item)
        else:
            if len(current) >= 2:
                sets.append(current)
            current = [item]
    if len(current) >= 2:
        sets.append(current)

    errors: list[str] = []
    unmarked = 0
    for option_set in sets:
        first = option_set[0][0]
        last = option_set[-1][0]
        span = "\n".join(lines[first - 1:last])
        markers = len(DEFAULT_MARKER_RE.findall(span))
        if markers >= 2:
            errors.append(
                f"{rel}:{first}: option set has {markers} [default] markers, "
                f"expected exactly one")
        elif markers == 0:
            unmarked += 1

    allowed = DEFAULT_BASELINE.get(rel, 0)
    if unmarked > allowed:
        errors.append(
            f"{rel}: {unmarked} option set(s) with no [default] marker, "
            f"baseline {allowed}. Mark one option [default].")
    elif allowed and unmarked < allowed:
        errors.append(
            f"{rel}: baseline {allowed} is stale, the file now has "
            f"{unmarked}. Delete the DEFAULT_BASELINE entry.")
    return errors


def _fenced_blocks(text: str) -> list[str]:
    blocks = []
    current = []
    fence = None
    for line in text.splitlines():
        stripped = line.strip()
        if fence is None:
            if stripped.startswith("```") or stripped.startswith("~~~"):
                fence = stripped[:3]
                current = []
            continue
        if stripped.startswith(fence):
            blocks.append("\n".join(current))
            fence = None
            current = []
            continue
        current.append(line)
    return blocks


def _contains_token_present(token: str, text: str) -> bool:
    stripped = token.strip("*").strip(":").strip()
    if stripped and stripped in text:
        return True
    words = [w for w in re.split(r"[^A-Za-z0-9]+", stripped) if len(w) > 2]
    return bool(words) and all(w in text for w in words)


def _has_all_fallback_markers(path: Path, defn: dict) -> bool:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    if "fallback" not in text.lower():
        return False
    for h in defn.get("headings", []):
        if h not in text:
            return False
    for n, _ in defn.get("fields", []):
        if n not in text:
            return False
    for c in defn.get("contains", []):
        if not _contains_token_present(c, text):
            return False
    return True


def _has_fallback_markers(path: Path, defn: dict) -> bool:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return False
    if "fallback" not in text.lower():
        return False
    for h in defn.get("headings", []):
        if h in text:
            return True
    for n, _ in defn.get("fields", []):
        if n in text:
            return True
    for c in defn.get("contains", []):
        if _contains_token_present(c, text):
            return True
    return False


def _designated_fallback_file(skill: Path, needle_rel: str, kind_key: str, defn: dict) -> Path | None:
    kind_name = kind_key.split(":", 1)[0]
    if kind_name in ("spec", "brainstorm"):
        cand = skill / "references" / "spec-format.md"
        if cand.exists():
            return cand
    needle_file = skill / needle_rel
    if needle_file.exists() and _has_all_fallback_markers(needle_file, defn):
        return needle_file
    refs = skill / "references"
    if refs.is_dir():
        for p in sorted(refs.rglob("*.md")):
            if _has_all_fallback_markers(p, defn):
                return p
    if needle_file.exists() and _has_fallback_markers(needle_file, defn):
        return needle_file
    if refs.is_dir():
        for p in sorted(refs.rglob("*.md")):
            if _has_fallback_markers(p, defn):
                return p
    return None


def format_contract_check(skill: Path) -> list[str]:
    """Fail when a format fallback drifts or a full template returns.

    A format kind whose skill carries no fallback-marked file is
    skipped by design. The slim machine-contract skills carry the
    format needle without fallback prose. Fallback-present files are
    still checked. The mutated-fallback fixture still fails.
    """
    if FORMAT_KINDS is None:
        return []
    specs = CONTRACTS.get(skill.name, {})
    errors: list[str] = []
    checked_fallbacks: set[Path] = set()
    for rel, needles in specs.items():
        for needle in needles:
            m = re.search(r"artefact format --kind\s+(\S+)\s+--target\s+(\S+)", needle)
            if not m:
                continue
            kind_key = f"{m.group(1)}:{m.group(2)}"
            defn = FORMAT_KINDS.get(kind_key)
            if defn is None:
                continue
            fallback = _designated_fallback_file(skill, rel, kind_key, defn)
            if fallback is None:
                # No fallback-marked file, so this kind is skipped by design.
                continue
            rel_fb = fallback.relative_to(REPO).as_posix()
            try:
                fb_text = fallback.read_text(encoding="utf-8")
            except OSError:
                errors.append(f"{rel_fb}: cannot read fallback file for {kind_key}")
                continue
            for heading in defn.get("headings", []):
                if heading not in fb_text:
                    errors.append(
                        f"{rel_fb}: fallback missing heading `{heading}` for {kind_key}")
            fields = [n for n, _ in defn.get("fields", [])]
            if fields:
                for field in fields:
                    if field not in fb_text:
                        errors.append(
                            f"{rel_fb}: fallback missing field `{field}` for {kind_key}")
            for token in defn.get("contains", []):
                if not _contains_token_present(token, fb_text):
                    errors.append(
                        f"{rel_fb}: fallback missing token `{token}` for {kind_key}")
            if fallback in checked_fallbacks:
                continue
            checked_fallbacks.add(fallback)
            headings = list(defn.get("headings", []))
            if len(headings) >= 4:
                for block in _fenced_blocks(fb_text):
                    count = sum(1 for line in block.splitlines()
                                if line.startswith("## ") and line[3:].strip() in headings)
                    if count >= 4:
                        errors.append(
                            f"{rel_fb}: fenced block contains {count} kind headings for {kind_key}; full template reintroduced")
                        break
    # also scan reference/guidance files in skills with format contracts
    if specs:
        refs = skill / "references"
        if refs.is_dir():
            for p in sorted(refs.rglob("*.md")):
                if p in checked_fallbacks:
                    continue
                try:
                    fb_text = p.read_text(encoding="utf-8")
                except OSError:
                    continue
                rel_fb = p.relative_to(REPO).as_posix()
                # check against any kind referenced by this skill
                for rel, needles in specs.items():
                    for needle in needles:
                        m = re.search(r"artefact format --kind\s+(\S+)\s+--target\s+(\S+)", needle)
                        if not m:
                            continue
                        kind_key = f"{m.group(1)}:{m.group(2)}"
                        defn = FORMAT_KINDS.get(kind_key)
                        if defn is None:
                            continue
                        headings = list(defn.get("headings", []))
                        if len(headings) < 4:
                            continue
                        for block in _fenced_blocks(fb_text):
                            count = sum(1 for line in block.splitlines()
                                        if line.startswith("## ") and line[3:].strip() in headings)
                            if count >= 4:
                                errors.append(
                                    f"{rel_fb}: fenced block contains {count} kind headings for {kind_key}; full template reintroduced")
                                break
                        else:
                            continue
                        break
                    else:
                        continue
                    break
    return errors


def main(argv: list[str]) -> int:
    only = argv[argv.index("--skill") + 1] if "--skill" in argv else None
    all_skills = find_skills()
    skills = all_skills
    if only:
        skills = [s for s in skills
                  if s.relative_to(REPO).as_posix() == only or s.name == only]
        if not skills:
            print(f"no skill named {only!r}")
            return 2

    roster = {s.name for s in all_skills}
    failures = 0
    for skill in skills:
        name = skill.relative_to(REPO).as_posix()
        errs = check_skill(skill)
        errs += routing_check(skill, roster)
        errs += frontmatter_check(skill)
        errs += contract_check(skill)
        errs += identity_phrase_check(skill)
        errs += format_contract_check(skill)
        errs += message_check(skill)
        errs += ste_check(skill)
        errs += interp_check(skill)
        errs += default_check(skill)
        errs += solo_install_check(skill)
        if errs:
            failures += 1
            print(f"FAIL {name}")
            for e in errs:
                print(f"  {e}")
        else:
            print(f"ok   {name}")

    if STE_LINT is None:
        failures += 1
        print("FAIL dev-tools/ste-lint/ste_lint/cli.py: missing; the STE prose check cannot run")

    if FORMAT_KINDS is None:
        failures += 1
        print("FAIL dev-tools/artefact/artefact/format.py: missing; the format contract check cannot run")

    print("--- nested skills ---")
    nest_errs = nested_skill_check()
    if nest_errs:
        failures += 1
        for e in nest_errs:
            print(f"  {e}")
    else:
        print("ok   no skill is nested inside another")

    print("--- syntax ---")
    repo_files = [p for s in skills for p in scan_files(s)
                  if p.suffix in (".sh", ".py", ".js", ".cjs")
                  or (p.suffix == "" and p.parent.name == "scripts")]
    syn_errs = syntax_check(repo_files)
    if syn_errs:
        failures += 1
        for e in syn_errs:
            print(f"  {e}")
    else:
        print(f"ok   {len(repo_files)} script files parse")

    print("--- vendored copies ---")
    vend_errs = vendored_copies_check(
        [p for s in skills for p in scan_files(s)],
        [p for s in all_skills for p in scan_files(s)])
    if vend_errs:
        failures += 1
        for e in vend_errs:
            print(f"  {e}")
    else:
        print("ok   every duplicated script is identical")

    print("--- required script copies ---")
    req_errs = required_script_copies_check()
    if req_errs:
        failures += 1
        for e in req_errs:
            print(f"  {e}")
    else:
        print("ok   required script copies are present and identical")

    if failures:
        print("\nFAILURES: see above")
        return 1
    print(f"\n{len(skills)} skills pass")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
