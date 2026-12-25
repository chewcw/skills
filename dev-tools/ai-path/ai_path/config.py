"""The repository's directory map, and the environment variable that beats it."""

import os
from pathlib import Path

ENV_KEYS = {
    "specs": "QUEUE_SPECS_DIR",
    "plans": "QUEUE_PLANS_DIR",
    "plan_index": "QUEUE_PLAN_INDEX",
    "seal": "QUEUE_SEAL_FILE",
    "inbox": "QUEUE_INBOX_DIR",
    "evidence": "AI_EVIDENCE_DIR",
    "brainstorm": "AI_BRAINSTORM_DIR",
    "candidate-constraints": "AI_CANDIDATE_CONSTRAINTS_DIR",
    "fitness-functions": "AI_FITNESS_FUNCTIONS_DIR",
    "intent": "AI_INTENT_DIR",
    "retros": "AI_RETROS_DIR",
    "releases": "AI_RELEASES_DIR",
    "sdd": "AI_SDD_DIR",
    "out-of-scope": "AI_OUT_OF_SCOPE_DIR",
    "shared": "AI_PATHS_SHARED",
    # store.<kind> is a file setting only; it has no environment variable.
    "store": "AI_PATHS_STORE",
}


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


class Settings:
    """One project's resolved settings. The environment beats the file beats nothing."""

    def __init__(self, project=None):
        self._file = read(project.settings_file) if project is not None else {}

    def get(self, key, default=""):
        from_env = os.environ.get(ENV_KEYS.get(key, ""), "")
        if from_env:
            return from_env
        return self._file.get(key, "") or default

    def explicit(self, key):
        """The configured value, or an empty string when nothing sets one."""
        from_env = os.environ.get(ENV_KEYS.get(key, ""), "")
        return from_env or self._file.get(key, "")


def settings(project=None):
    return Settings(project)
