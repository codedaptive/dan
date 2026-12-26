import errno
from contextlib import suppress
from pathlib import Path

from dan.failures.append_unless_logged import append_unless_logged
from dan.paths.fault_log import fault_log_path
from dan.paths.program_name import program_name
from dan.ports.session import RuntimePorts
from dan.runtime.storage import discard


def discard_logged(ports: RuntimePorts, path: Path) -> None:
    """Remove a folder; write a fault line when the removal fails."""
    error = discard(ports.files, path)
    if error is None or error.errno == errno.ENOENT:
        return
    with suppress(OSError):
        append_unless_logged(
            ports.files,
            ports.clock,
            fault_log_path(ports.files.expanduser("~", strict=True)),
            tool=program_name("codeteam"),
            version="5.5",
            reason="folder not removed",
            folder=str(path),
            minutes_lost=0.0,
        )
