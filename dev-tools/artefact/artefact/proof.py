# dev-tools/artefact/artefact/proof.py
from __future__ import annotations
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

from . import paths, plan as plan_mod
from .spec import parse_criteria


def _git_bytes(root, args):
    r = subprocess.run(["git", *args], cwd=root, capture_output=True)
    if r.returncode != 0:
        message = r.stderr.decode(errors="replace").strip() or r.stdout.decode(errors="replace").strip() or "git failed"
        raise paths.Refused(f"git {' '.join(args)} failed: {message}")
    return r.stdout


def fingerprint(root, exclude=()):
    root = Path(root)
    excluded = set()
    for item in exclude:
        try:
            excluded.add(Path(item).resolve())
        except OSError:
            excluded.add(Path(item))
    head = _git_bytes(root, ["rev-parse", "HEAD"]).strip()
    diff = _git_bytes(root, ["diff", "HEAD", "--binary"])
    names = sorted(n for n in _git_bytes(root, ["ls-files", "--others", "--exclude-standard", "-z"]).split(b"\0") if n)
    digest = hashlib.sha256()
    digest.update(head + b"\0" + diff + b"\0")
    for name in names:
        path = root / os.fsdecode(name)
        try:
            if path.resolve() in excluded:
                continue
        except OSError:
            pass
        data = path.read_bytes()
        digest.update(name + b"\0" + hashlib.sha256(data).digest() + b"\0")
    return digest.hexdigest()


def _receipt_path(plan_dir):
    if plan_dir is None:
        return paths.sdd_dir("_proof") / "proof.json"
    return paths.sdd_dir(plan_dir.name) / "proof.json"


def _criteria_path(plan_dir):
    if plan_dir is None:
        return paths.sdd_dir("_proof") / "criteria.json"
    return paths.sdd_dir(plan_dir.name) / "criteria.json"


def _criteria_rerun_form(plan_target, spec):
    if plan_target:
        return f"artefact proof run --plan {plan_target} --spec {spec}"
    return f"artefact proof run --spec {spec}"


def _plan_dir_or_none(target):
    if target is None:
        return None
    return plan_mod._plan_dir(target)


def _refuse_inside_plan(receipt, plan_dir):
    if plan_dir is None:
        return
    try:
        receipt.resolve().relative_to(plan_dir.resolve())
    except ValueError:
        return
    print(f"error: proof receipt would be written inside the plan directory: {receipt}; choose a scratch location outside the plan", file=sys.stderr)
    raise SystemExit(1)


def run(plan: str | None, name: str, command: list[str]) -> int:
    plan_dir = _plan_dir_or_none(plan)
    if plan_dir is None and plan is not None:
        return 1
    root = paths.repo_root()
    cmd = list(command)
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    text = " ".join(cmd)
    if not text.strip():
        print("error: proof run needs a command after --; run: artefact proof run -- <cmd>", file=sys.stderr)
        return 1
    receipt = _receipt_path(plan_dir)
    _refuse_inside_plan(receipt, plan_dir)
    result = subprocess.run(text, shell=True, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    fp = fingerprint(root, exclude=(receipt, _criteria_path(plan_dir)))
    data = {
        "command": text,
        "exit_code": result.returncode,
        "status": "passed" if result.returncode == 0 else "failed",
        "fingerprint": fp,
        "output": result.stdout,
        "output_tail": result.stdout.splitlines()[-40:],
        "name": name,
    }
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(data, indent=2) + "\n")
    print("Verified:")
    print(f"- Command: {text}")
    print(f"- Exit: {result.returncode}")
    print(f"- Output: {receipt}")
    print(f"- Tree: {fp[:12]}")
    return 1 if result.returncode != 0 else 0


def run_criteria(plan: str | None, spec: str) -> int:
    plan_dir = _plan_dir_or_none(plan)
    if plan_dir is None and plan is not None:
        return 1
    spec_path = Path(spec)
    if not spec_path.is_file():
        print(f"error: spec file not found: {spec}", file=sys.stderr)
        return 1
    criteria = parse_criteria(spec_path.read_text())
    if not criteria:
        print(f"error: spec holds no Success Criteria bullets: {spec}", file=sys.stderr)
        return 1
    groups: dict[str, list[str]] = {}
    manual: list[str] = []
    for item in criteria:
        if item["manual"]:
            manual.append(item["id"])
        elif item["command"]:
            groups.setdefault(item["command"], []).append(item["id"])
        else:
            print(f"error: criterion {item['id']} has no Proof command; run: artefact spec check {spec}", file=sys.stderr)
            return 1
    receipt = _criteria_path(plan_dir)
    _refuse_inside_plan(receipt, plan_dir)
    root = paths.repo_root()
    results = []
    print("Verified:")
    for command, ids in groups.items():
        result = subprocess.run(command, shell=True, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        results.append({"command": command, "ids": ids, "exit_code": result.returncode,
                        "status": "passed" if result.returncode == 0 else "failed",
                        "output_tail": result.stdout.splitlines()[-40:]})
        print(f"- {', '.join(ids)}: {command} exit {result.returncode}")
    for cid in manual:
        print(f"- {cid}: manual (not machine-proven)")
    fp = fingerprint(root, exclude=(receipt, _receipt_path(plan_dir)))
    data = {"spec": str(spec_path), "fingerprint": fp, "criteria": results, "manual": manual}
    receipt.parent.mkdir(parents=True, exist_ok=True)
    receipt.write_text(json.dumps(data, indent=2) + "\n")
    print(f"- Output: {receipt}")
    print(f"- Tree: {fp[:12]}")
    return 1 if any(entry["exit_code"] != 0 for entry in results) else 0


def _require_suite(plan: str | None) -> int:
    plan_dir = _plan_dir_or_none(plan)
    if plan_dir is None and plan is not None:
        return 1
    root = paths.repo_root()
    receipt = _receipt_path(plan_dir)
    if not receipt.exists():
        rerun = _rerun_form(plan, "<cmd>")
        print(f"error: proof receipt missing: {receipt}; run: {rerun}", file=sys.stderr)
        return 1
    try:
        data = json.loads(receipt.read_text())
    except (OSError, json.JSONDecodeError) as error:
        rerun = _rerun_form(plan, "<cmd>")
        print(f"error: proof receipt malformed: {receipt}: {error}; run: {rerun}", file=sys.stderr)
        return 1
    command = data.get("command", "<cmd>")
    rerun = _rerun_form(plan, command)
    if data.get("exit_code") != 0:
        print(f"error: proof receipt failed: command exited {data.get('exit_code')}: {receipt}; run: {rerun}", file=sys.stderr)
        return 1
    current = fingerprint(root, exclude=(receipt, _criteria_path(plan_dir)))
    recorded = data.get("fingerprint", "")
    if current != recorded:
        print(f"error: proof receipt stale: tree changed since {recorded[:12]} (now {current[:12]}): {receipt}; run: {rerun}", file=sys.stderr)
        return 1
    print(f"proof ok: {current[:12]}")
    return 0


def _require_criteria(plan_target, spec) -> int:
    plan_dir = _plan_dir_or_none(plan_target)
    if plan_dir is None and plan_target is not None:
        return 1
    spec_path = Path(spec)
    if not spec_path.is_file():
        print(f"error: spec file not found: {spec}", file=sys.stderr)
        return 1
    receipt = _criteria_path(plan_dir)
    rerun = _criteria_rerun_form(plan_target, spec)
    if not receipt.exists():
        print(f"error: criteria receipt missing: {receipt}; run: {rerun}", file=sys.stderr)
        return 1
    try:
        data = json.loads(receipt.read_text())
    except (OSError, json.JSONDecodeError) as error:
        print(f"error: criteria receipt malformed: {receipt}: {error}; run: {rerun}", file=sys.stderr)
        return 1
    stored: dict[str, dict] = {}
    for entry in data.get("criteria", []):
        for cid in entry.get("ids", []):
            stored[cid] = entry
    parsed = parse_criteria(spec_path.read_text())
    if not parsed:
        print(f"error: criteria missing: spec holds no Success Criteria bullets: {spec_path}; run: {rerun}", file=sys.stderr)
        return 1
    manual_now = []
    for item in parsed:
        if item["manual"]:
            if item["id"] in stored:
                print(f"error: criterion {item['id']} mismatched: spec marks it manual but receipt holds a code entry: {receipt}; run: {rerun}", file=sys.stderr)
                return 1
            manual_now.append(item["id"])
            continue
        entry = stored.get(item["id"])
        if entry is None:
            print(f"error: criterion {item['id']} receipt missing: {receipt}; run: {rerun}", file=sys.stderr)
            return 1
        if entry.get("command") != item["command"]:
            print(f"error: criterion {item['id']} mismatched: spec command changed since {receipt}; run: {rerun}", file=sys.stderr)
            return 1
        if entry.get("exit_code") != 0:
            print(f"error: criterion {item['id']} failed: command exited {entry.get('exit_code')}: {receipt}; run: {rerun}", file=sys.stderr)
            return 1
    root = paths.repo_root()
    current = fingerprint(root, exclude=(receipt, _receipt_path(plan_dir)))
    if current != data.get("fingerprint", ""):
        print(f"error: criteria receipt stale: tree changed since {data.get('fingerprint', '')[:12]} (now {current[:12]}): {receipt}; run: {rerun}", file=sys.stderr)
        return 1
    for cid in manual_now:
        print(f"manual: {cid} (not machine-proven)")
    print(f"proof ok: {current[:12]}")
    return 0


def require(plan: str | None, spec: str | None = None) -> int:
    if _require_suite(plan) != 0:
        return 1
    if spec is None:
        return 0
    return _require_criteria(plan, spec)


def _rerun_form(plan_target, command):
    if plan_target:
        return f"artefact proof run --plan {plan_target} -- {command}"
    return f"artefact proof run -- {command}"
