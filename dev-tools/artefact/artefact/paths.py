# dev-tools/artefact/artefact/paths.py
import os, shutil, subprocess
from pathlib import Path
PLAN_INDEX = "00-index.md"
_KEYS = {"plans": ("QUEUE_PLANS_DIR", ".ai/plans", True),
         "sdd": ("AI_SDD_DIR", ".ai/sdd", True),
         "seal": ("QUEUE_SEAL_FILE", "SEAL.sha256", False),
         "specs": ("QUEUE_SPECS_DIR", ".ai/specs", True),
         "intent": ("AI_INTENT_DIR", ".ai/intent", True)}
class Refused(Exception):
    pass
def _git_root():
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ""
def repo_root():
    root = _git_root()
    if not root:
        raise Refused("not inside a git repository; run inside a checkout")
    return Path(root)
def _file_values(root):
    override = os.environ.get("AI_PATHS_FILE", "")
    settings = Path(override) if override else (Path(root) / ".ai-paths" if root else Path(".ai-paths"))
    values = {}
    try:
        lines = settings.read_text().splitlines()
    except OSError:
        return values
    for line in lines:
        line = line.split("#", 1)[0].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key.strip() and value.strip():
            values[key.strip()] = value.strip()
    return values
def _ai_path_env():
    if not shutil.which("ai-path"):
        return {}
    r = subprocess.run(["ai-path", "env"], capture_output=True, text=True)
    if r.returncode != 0:
        return {}
    return dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)
def _value(key):
    var, default, is_dir = _KEYS[key]
    root = _git_root()
    mapped = _ai_path_env()
    if mapped:
        value = mapped.get(var, "") or default
    else:
        value = os.environ.get(var, "") or _file_values(root).get(key, "") or default
    if is_dir and not Path(value).is_absolute():
        if not root:
            raise Refused(f"cannot resolve {key} path {value}: not inside a git repository; run inside a checkout or set {var} to an absolute path")
        value = str(Path(root) / value)
    return value
def plans_dir():
    return Path(_value("plans"))
def specs_dir():
    return Path(_value("specs"))
def intent_dir():
    return Path(_value("intent"))
def sdd_dir(name=""):
    base = Path(_value("sdd"))
    if name and ("/" in name or name in (".", "..")):
        raise Refused(f"sdd name must be one path segment: {name}")
    return base / name if name else base
def seal_name():
    return _value("seal")
