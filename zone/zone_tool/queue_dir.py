"""The build queue's folder: CODETEAM_QUEUE_DIR (a leading `~` read as HOME), else <repo>/run/queue."""
import os
from pathlib import Path


# The build queue: `zone-tool job submit` hands a test run to the runner (bin/codeteam-buildq), which starts it
# when its class's share and the machine allow. Every job is one file, Q/<ticket>.json; the submitter, the
# waiters and the runner each change it only while holding Q/.lock, so none overwrites another's change.
HERE = Path(__file__).resolve().parents[2] / "bin"


def queue_dir():
    return Path(os.path.expanduser(os.environ.get("CODETEAM_QUEUE_DIR") or HERE.parent / "run" / "queue"))
