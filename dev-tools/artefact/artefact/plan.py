# dev-tools/artefact/artefact/plan.py
from __future__ import annotations
import hashlib
import re
import sys
from datetime import datetime
from pathlib import Path
from . import paths
from .spec import parse_criteria, parse_item_ids


def create(name: str, issue: int = 0, now: str | None = None) -> int:
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        print(f"error: plan name must use lowercase letters, digits, and hyphens: {name}", file=sys.stderr)
        return 1
    if issue < 0:
        print(f"error: issue must not be negative: {issue}", file=sys.stderr)
        return 1
    stamp = now if now is not None else datetime.now().strftime("%Y-%m-%d-%H%M%S")
    directory = paths.plans_dir() / f"{stamp}-{name}"
    try:
        directory.mkdir(parents=True, exist_ok=False)
    except FileExistsError:
        print(f"error: plan directory exists: {directory}; choose another name or wait one second", file=sys.stderr)
        return 1
    print(directory)
    print(directory / paths.PLAN_INDEX)
    return 0


def _plan_dir(target: str) -> Path | None:
    path = Path(target)
    if path.is_dir():
        return path
    if path.is_file():
        if path.name == paths.PLAN_INDEX or re.fullmatch(r"[0-9]{2}-[A-Za-z0-9-]+\.md", path.name):
            return path.parent
    print(f"error: not a plan directory, index file, or task file: {target}", file=sys.stderr)
    return None


def _frontmatter(path: Path) -> dict[str, str]:
    lines = path.read_text().splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    data: dict[str, str] = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        if ":" in line:
            key, value = line.split(":", 1)
            data[key.strip()] = value.strip()
    return data


def _line_number(lines: list[str], needle: str) -> int:
    for i, line in enumerate(lines, 1):
        if needle in line:
            return i
    return 0


def _task_level(lines: list[str], default: str) -> str:
    for line in lines:
        m = re.match(r"\*\*Detail:\*\*\s*([A-Za-z-]+)", line.strip())
        if m:
            return m.group(1)
    return default


def findings(plan_dir: Path) -> list[str]:
    out: list[str] = []
    index = plan_dir / paths.PLAN_INDEX
    if not index.exists():
        out.append(f"{paths.PLAN_INDEX}:0: INDEX-MISSING missing {paths.PLAN_INDEX}")
        return out
    index_lines = index.read_text().splitlines()
    fm = _frontmatter(index)
    stage = fm.get("stage", "")
    if stage != "plan":
        line = _line_number(index_lines, "stage:")
        out.append(f"{paths.PLAN_INDEX}:{line}: INDEX-STAGE stage must be plan")
    issue = fm.get("issue", "")
    if not re.fullmatch(r"0|[1-9][0-9]*", issue):
        line = _line_number(index_lines, "issue:")
        out.append(f"{paths.PLAN_INDEX}:{line}: INDEX-ISSUE issue must be 0 or a positive integer")
    detail = ""
    m = re.search(r"\*\*Detail level:\*\*\s*([A-Za-z-]+)", index.read_text())
    if m:
        detail = m.group(1)
    if detail not in {"signatures", "tests-full", "full"}:
        line = _line_number(index_lines, "**Detail level:**")
        out.append(f"{paths.PLAN_INDEX}:{line}: DETAIL-MISSING detail level must be signatures, tests-full, or full")
    if len(index_lines) > 100:
        out.append(f"{paths.PLAN_INDEX}:0: INDEX-CAP index has {len(index_lines)} lines (max 100)")

    task_files = []
    for p in sorted(plan_dir.iterdir()):
        if not p.is_file() or p.suffix != ".md" or p.name == paths.PLAN_INDEX:
            continue
        task_files.append(p)
    valid_names: list[str] = []
    for p in task_files:
        if not re.fullmatch(r"[0-9]{2}-[A-Za-z0-9-]+\.md", p.name):
            out.append(f"{p.name}:0: TASK-NAME task file name must match NN-slug.md")
        else:
            valid_names.append(p.name)
    valid_names = sorted(valid_names)
    expected = [f"{i:02d}" for i in range(1, len(valid_names) + 1)]
    actual = [name[:2] for name in valid_names]
    if valid_names and actual != expected:
        out.append(f"{paths.PLAN_INDEX}:0: TASK-SEQUENCE task files must number sequentially from 01")

    table_names: list[tuple[str, int]] = []
    in_tasks = False
    for i, line in enumerate(index_lines, 1):
        if line.strip().lower() == "## tasks":
            in_tasks = True
            continue
        if in_tasks and line.startswith("## "):
            break
        if not in_tasks or not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 2:
            continue
        file_cell = cells[1]
        if file_cell.lower() == "file" or set(file_cell) <= {"-"}:
            continue
        if re.search(r"[0-9]{2}-[A-Za-z0-9-]+\.md", file_cell):
            table_names.append((file_cell, i))

    table_set = {name for name, _ in table_names}
    disk_set = {p.name for p in task_files}
    seen: set[str] = set()
    for name, line in table_names:
        if name in seen:
            out.append(f"{paths.PLAN_INDEX}:{line}: TASK-TABLE duplicate task file in table: {name}")
        seen.add(name)
    for name in sorted(disk_set - table_set):
        out.append(f"{paths.PLAN_INDEX}:0: TASK-TABLE task file not listed in Tasks table: {name}")
    for name, line in table_names:
        if name not in disk_set:
            out.append(f"{paths.PLAN_INDEX}:{line}: TASK-TABLE table lists missing task file: {name}")

    caps = {"signatures": 80, "tests-full": 150, "full": 200}
    plan_default = detail if detail in caps else "tests-full"
    for p in task_files:
        lines = p.read_text().splitlines()
        level = _task_level(lines, plan_default)
        # validate task detail override when present
        for i, line in enumerate(lines, 1):
            m = re.match(r"\*\*Detail:\*\*\s*(\S+)", line.strip())
            if m and m.group(1) not in caps:
                out.append(f"{p.name}:{i}: DETAIL-MISSING detail must be signatures, tests-full, or full")
                level = plan_default
                break
        cap = caps.get(level, caps[plan_default])
        if len(lines) > cap:
            out.append(f"{p.name}:0: TASK-CAP task has {len(lines)} lines (max {cap} for {level})")

    def scan_placeholders(path: Path, lines: list[str]) -> None:
        fence = False
        pat = re.compile(r"(?<![A-Za-z0-9_])(TBD|TODO|FIXME)(?![A-Za-z0-9_])|\?\?\?")
        for i, line in enumerate(lines, 1):
            stripped = line.strip()
            if stripped.startswith("```") or stripped.startswith("~~~"):
                fence = not fence
                continue
            if fence:
                continue
            m = pat.search(line)
            if m:
                out.append(f"{path.name}:{i}: PLACEHOLDER contains {m.group(0)}")

    scan_placeholders(index, index_lines)
    for p in task_files:
        scan_placeholders(p, p.read_text().splitlines())

    spec_ref = fm.get("spec", "")
    if spec_ref:
        spec_path_str = spec_ref.rsplit("@", 1)[0] if "@" in spec_ref else spec_ref
        spec_path = Path(spec_path_str)
        if not spec_path.is_file():
            out.append(f"{paths.PLAN_INDEX}:0: CRITERIA-SPEC spec file not found: {spec_path_str}")
        else:
            spec_text = spec_path.read_text()
            defined_sc = {item["id"] for item in parse_criteria(spec_text) if item["id"]}
            defined = defined_sc | parse_item_ids(spec_text)
            cited: dict[str, list[str]] = {}
            for p in task_files:
                for i, line in enumerate(p.read_text().splitlines(), 1):
                    if "**Acceptance:**" in line:
                        for cid in re.findall(r"(?:SC|US|DEC|SM|TD|OOS)-[0-9]+", line.split("**Acceptance:**", 1)[1]):
                            cited.setdefault(cid, []).append(f"{p.name}:{i}")
            for cid, sites in cited.items():
                if cid not in defined:
                    for site in sites:
                        out.append(f"{site}: CRITERIA-UNDEFINED {cid} is not defined in {spec_path_str}")
            for cid in sorted(defined_sc - set(cited)):
                out.append(f"{paths.PLAN_INDEX}:0: CRITERIA-UNCITED {cid} is cited by no task")
            if "**Derived criteria:**" not in index.read_text():
                out.append(f"{paths.PLAN_INDEX}:0: CRITERIA-DERIVED no Derived criteria line in the plan index")

    if len(task_files) > 12:
        print(f"warning: {len(task_files)} tasks; more than 12 is a scope signal")

    return out


def check(target: str) -> int:
    plan_dir = _plan_dir(target)
    if plan_dir is None:
        return 1
    items = findings(plan_dir)
    for item in items:
        print(item)
    return 1 if items else 0


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _plan_files(plan_dir: Path) -> list[Path]:
    return sorted(plan_dir.glob("[0-9][0-9]-*.md"))


def seal(target: str) -> int:
    plan_dir = _plan_dir(target)
    if plan_dir is None:
        return 1
    items = findings(plan_dir)
    if items:
        for item in items:
            print(item)
        return 1
    files = _plan_files(plan_dir)
    seal_path = plan_dir / paths.seal_name()
    lines = [f"{_sha256(p)}  {p.name}\n" for p in files]
    seal_path.write_text("".join(lines))
    print(f"sealed {len(files)} files")
    print(seal_path)
    return 0


def verify(target: str) -> int:
    plan_dir = _plan_dir(target)
    if plan_dir is None:
        return 1
    seal_path = plan_dir / paths.seal_name()
    if not seal_path.exists():
        print(f"error: missing seal: {seal_path}; run: artefact plan seal {plan_dir}", file=sys.stderr)
        return 1
    content = seal_path.read_text()
    if content == "":
        print(f"{paths.seal_name()}:0: SEAL-MALFORMED empty seal")
        return 1
    raw_lines = content.splitlines()
    entries: list[tuple[str, str]] = []
    for line in raw_lines:
        m = re.fullmatch(r"([0-9a-f]{64})  ([^/\\]+)", line)
        if not m:
            print(f"{paths.seal_name()}:0: SEAL-MALFORMED malformed line")
            return 1
        name = m.group(2)
        if name == ".." or "/" in name or "\\" in name:
            print(f"{paths.seal_name()}:0: SEAL-MALFORMED invalid path")
            return 1
        entries.append((m.group(1), name))
    if not entries:
        print(f"{paths.seal_name()}:0: SEAL-MALFORMED empty seal")
        return 1
    failures: list[str] = []
    listed = {name for _, name in entries}
    passed = 0
    for digest, name in entries:
        path = plan_dir / name
        if not path.exists():
            failures.append(f"{name}: missing")
        elif _sha256(path) != digest:
            failures.append(f"{name}: changed")
        else:
            passed += 1
    for path in _plan_files(plan_dir):
        if path.name not in listed:
            failures.append(f"{path.name}: unlisted")
    if failures:
        for line in failures:
            print(line)
        print("Re-read only these files from disk, run a scoped re-review, then run:")
        print(f"artefact plan seal {plan_dir}")
        return 1
    print(f"verified {passed} files")
    return 0

import shutil as _shutil

def archive(issue: int, keep: str, dry_run: bool = False) -> int:
    if issue <= 0:
        print(f"error: issue must be a positive integer: {issue}", file=sys.stderr)
        return 1
    plans_root = paths.plans_dir()
    keep_path = Path(keep).resolve()
    matches: list[Path] = []
    for child in sorted(plans_root.iterdir()):
        if not child.is_dir() or child.name == "archive":
            continue
        fm = _frontmatter(child / paths.PLAN_INDEX)
        if fm.get("issue", "") != str(issue):
            continue
        if child.resolve() == keep_path:
            continue
        matches.append(child)
    destinations: list[tuple[Path, Path]] = []
    collisions: list[Path] = []
    for src in matches:
        dst = plans_root / "archive" / src.name
        destinations.append((src, dst))
        if dst.exists():
            collisions.append(dst)
    if collisions:
        for dst in collisions:
            print(f"error: archive target exists: {dst}; move it or choose another name", file=sys.stderr)
        return 1
    if not matches:
        print("nothing to archive")
        return 0
    if not dry_run:
        (plans_root / "archive").mkdir(parents=True, exist_ok=True)
    for src, dst in destinations:
        if dry_run:
            print(f"would move {src} -> {dst}")
        else:
            _shutil.move(str(src), str(dst))
            print(f"moved {src} -> {dst}")
    return 0


def _progress_ledger(plan_target: str):
    plan_dir = _plan_dir(plan_target)
    if plan_dir is None:
        return None
    plan_dir = plan_dir.resolve()
    ledger = paths.sdd_dir(plan_dir.name) / "progress.md"
    ledger_resolved = ledger.resolve()
    try:
        inside = ledger_resolved == plan_dir or ledger_resolved.is_relative_to(plan_dir)
    except AttributeError:
        inside = str(ledger_resolved).startswith(str(plan_dir) + "/") or ledger_resolved == plan_dir
    if inside:
        print(f"error: scratch directory {ledger_resolved} is inside the plan directory {plan_dir}; set sdd outside plans", file=sys.stderr)
        return None
    title = f"# SDD ledger — plan: {plan_dir}"
    return plan_dir, ledger_resolved, title


def progress(plan_target: str, init: bool = False, isolation: str = "", claim_issue: int = 0, artefact: str = "", task: int = 0, status: str = "", note: str = "", report: bool = False) -> int:
    resolved = _progress_ledger(plan_target)
    if resolved is None:
        return 1
    plan_dir, ledger, title = resolved
    if init:
        if not isolation:
            print("error: --init requires --isolation", file=sys.stderr)
            return 1
        if (claim_issue > 0) != bool(artefact):
            print("error: --claim-issue and --artefact must be given together", file=sys.stderr)
            return 1
        if ledger.exists():
            lines = ledger.read_text().splitlines()
            existing = lines[0] if lines else ""
            if existing != title:
                print(f"error: ledger names another plan: {ledger}; use the ledger for {plan_dir}", file=sys.stderr)
                return 1
            isolation_line = f"Isolation: {isolation}"
            iso_index = next((i for i, line in enumerate(lines) if line.startswith("Isolation:")), None)
            if iso_index is None:
                lines.insert(1, isolation_line)
            else:
                lines[iso_index] = isolation_line
            if claim_issue > 0 and not any(line.startswith("Claim:") for line in lines):
                claim_line = f"Claim: #{claim_issue} at agent:build, artefact: {artefact}"
                lines.insert(2, claim_line)
            ledger.write_text("\n".join(lines) + "\n")
        else:
            ledger.parent.mkdir(parents=True, exist_ok=True)
            lines = [title, f"Isolation: {isolation}"]
            if claim_issue > 0:
                lines.append(f"Claim: #{claim_issue} at agent:build, artefact: {artefact}")
            ledger.write_text("\n".join(lines) + "\n")
        print(ledger)
        return 0
    if report:
        if task <= 0:
            print("error: --report requires --task", file=sys.stderr)
            return 1
        if not ledger.exists():
            print(f"error: missing ledger: {ledger}; run: artefact plan progress --plan {plan_target} --init --isolation \"<isolation>\"", file=sys.stderr)
            return 1
        first = ledger.read_text().splitlines()[:1]
        existing = first[0] if first else ""
        if existing != title:
            print(f"error: ledger names another plan: {ledger}; use the ledger for {plan_dir}", file=sys.stderr)
            return 1
        body = sys.stdin.read()
        with ledger.open("a") as f:
            f.write(f"Task {task} report:\n{body}")
            if body and not body.endswith("\n"):
                f.write("\n")
        print(ledger)
        return 0
    if task > 0:
        if status not in {"complete", "blocked"}:
            print("error: --status must be complete or blocked", file=sys.stderr)
            return 1
        if not ledger.exists():
            print(f"error: missing ledger: {ledger}; run: artefact plan progress --plan {plan_target} --init --isolation \"<isolation>\"", file=sys.stderr)
            return 1
        first = ledger.read_text().splitlines()[:1]
        existing = first[0] if first else ""
        if existing != title:
            print(f"error: ledger names another plan: {ledger}; use the ledger for {plan_dir}", file=sys.stderr)
            return 1
        line = f"Task {task}: {status}"
        if note:
            line += f" — {note}"
        with ledger.open("a") as f:
            f.write(line + "\n")
        print(ledger)
        return 0
    print("error: progress requires --init, --task, or --report", file=sys.stderr)
    return 1
