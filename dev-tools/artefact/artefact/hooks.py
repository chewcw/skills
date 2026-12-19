# dev-tools/artefact/artefact/hooks.py
import subprocess, sys
from pathlib import Path
from . import paths
MANAGED_MARKER = "# managed by artefact"
COMMIT_MSG = '''#!/usr/bin/env python3
# managed by artefact
import sys
lines = [l for l in open(sys.argv[1]).read().splitlines() if not l.startswith("#")]
while lines and not lines[0].strip(): lines.pop(0)
while lines and not lines[-1].strip(): lines.pop()
def url(s): return "http://" in s or "https://" in s
if lines:
    title = lines[0]
    if len(title) > 50 and not url(title):
        sys.exit(f"commit-msg: title is {len(title)} characters, maximum is 50; shorten the title")
    if title.endswith(".") and not url(title):
        sys.exit("commit-msg: title ends with a period; remove the trailing period")
    for line in lines[1:]:
        if len(line) > 72 and not url(line):
            sys.exit(f"commit-msg: body line is {len(line)} characters, maximum is 72; wrap the line")
'''
PRE_COMMIT = '''#!/usr/bin/env python3
# managed by artefact
import subprocess, sys
from pathlib import Path
root = Path(subprocess.run(["git","rev-parse","--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())
raw = subprocess.run(["git","diff","--cached","--name-only","-z"], capture_output=True, check=True).stdout
seen = set()
for name in raw.split(b"\\0"):
    if not name: continue
    cur = (root / name.decode()).parent
    while True:
        if (cur / "SEAL.sha256").is_file():
            if cur not in seen:
                seen.add(cur)
                if subprocess.run(["artefact","plan","verify",str(cur)]).returncode != 0:
                    print(f"pre-commit: sealed plan failed verification; re-seal with: artefact plan seal {cur.relative_to(root).as_posix()}", file=sys.stderr)
                    sys.exit(1)
            break
        if cur == root or cur.parent == cur: break
        cur = cur.parent
'''
def _hook_dir(root):
    out = subprocess.run(["git", "rev-parse", "--git-path", "hooks"], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
    path = Path(out)
    if not path.is_absolute(): path = root / path
    path.mkdir(parents=True, exist_ok=True)
    return path
def install(force=False):
    root = paths.repo_root(); hooks = _hook_dir(root)
    scripts = {"commit-msg": COMMIT_MSG, "pre-commit": PRE_COMMIT}
    for name, text in scripts.items():
        target = hooks / name
        if target.exists():
            old = target.read_text()
            if MANAGED_MARKER not in old.splitlines()[:3] and not force:
                print(f"error: hook exists and is not managed by artefact: {target}; pass --force to replace it", file=sys.stderr)
                return 1
    for name, text in scripts.items():
        target = hooks / name
        target.write_text(text)
        target.chmod(0o755)
        print(f"installed {target}")
    return 0
