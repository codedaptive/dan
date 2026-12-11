"""model_turns_path: the machine-wide record of finished turns by model family (SPEC-api-retry-wait §2.1)."""
import os
from pathlib import Path


def model_turns_path() -> Path:
    """`$CODETEAM_MODEL_TURNS`, read at call time, else `~/.local/state/codeteam2/model-turns.json`."""
    env = os.environ.get("CODETEAM_MODEL_TURNS")
    return Path(env) if env else Path.home() / ".local/state/codeteam2/model-turns.json"
