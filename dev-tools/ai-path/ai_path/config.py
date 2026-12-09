"""The repository's directory map, and the environment variable that beats it."""

import os
from pathlib import Path

FILE_NAME = ".ai-paths"

ENV_KEYS = {
    "specs": "QUEUE_SPECS_DIR",
    "plans": "QUEUE_PLANS_DIR",
    "plan_index": "QUEUE_PLAN_INDEX",
    "seal": "QUEUE_SEAL_FILE",
    "inbox": "QUEUE_INBOX_DIR",
    "evidence": "AI_EVIDENCE_DIR",
    "intent": "AI_INTENT_DIR",
    "retros": "AI_RETROS_DIR",
    "sdd": "AI_SDD_DIR",
    "out-of-scope": "AI_OUT_OF_SCOPE_DIR",
    "shared": "AI_PATHS_SHARED",
}


def file_for(root):
    override = os.environ.get("AI_PATHS_FILE", "")
    if override:
        return Path(override).expanduser()
    return Path(root) / FILE_NAME


def read(path):
    """`key = value` lines. A blank value is not a value."""
    values = {}
    try:
        text = Path(path).read_text()
    except OSError:
        return values
    for line in text.splitlines():
        line = line.split("#", 1)[0].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        if key.strip() and value.strip():
            values[key.strip()] = value.strip()
    return values


def setting(root, key, default):
    from_env = os.environ.get(ENV_KEYS.get(key, ""), "")
    if from_env:
        return from_env
    return read(file_for(root)).get(key, "") or default


def shared(root):
    """Whether a gitignored artefact directory belongs to the main checkout."""
    value = setting(root, "shared", "true").strip().lower()
    return value not in ("false", "no", "0")
