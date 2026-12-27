"""Print a job's log."""
import sys
from pathlib import Path


def print_job_log(path: Path, *, ports) -> None:
    """The log at path on stdout, ended with a newline; nothing when it cannot be read."""
    try:
        log = ports.files.read_text(path, errors="replace")
    except OSError:
        return
    sys.stdout.write(log if log.endswith("\n") or not log else log + "\n")
