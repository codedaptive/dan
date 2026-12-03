"""resume_turn_path: the machine-wide turn for an agent-check resume (SPEC-agent-check-2026-12-02 §1.3)."""
import os
from pathlib import Path


def resume_turn_path() -> Path:
    """`$CODETEAM_RESUME_TURN`, read at call time, else `~/.local/state/codeteam2/resume-turn.json`."""
    env = os.environ.get("CODETEAM_RESUME_TURN")
    return Path(env) if env else Path.home() / ".local/state/codeteam2/resume-turn.json"
