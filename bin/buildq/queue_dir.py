import os
from pathlib import Path

from buildq import repo_root


def queue_dir() -> Path:
    """The build queue folder: CODETEAM_QUEUE_DIR with a leading ~ expanded when set and non-empty, else
    run/queue in this checkout."""
    value = os.environ.get("CODETEAM_QUEUE_DIR")
    return Path(os.path.expanduser(value)) if value else repo_root.ROOT / "run" / "queue"
