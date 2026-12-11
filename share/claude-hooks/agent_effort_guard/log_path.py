import os
from pathlib import Path

from agent_effort_guard.config import LOG_SUFFIX


def log_path():
    home = os.environ.get("CODETEAM_HOME")
    # parents[3] is the repo holding share/claude-hooks/agent_effort_guard/.
    return (Path(home).expanduser() if home else Path(__file__).resolve().parents[3]) / LOG_SUFFIX
