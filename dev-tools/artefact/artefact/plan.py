# dev-tools/artefact/artefact/plan.py
import re
import sys
from datetime import datetime
from . import paths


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
