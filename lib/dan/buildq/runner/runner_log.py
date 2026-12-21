import errno
from datetime import datetime
from pathlib import Path

from dan.buildq.dependencies import Ports
from dan.buildq.runner.constants import RUNNER_LOG_MAX_BYTES
from dan.buildq.runner.say import say


def _append(ports: Ports, path: Path, line: str) -> None:
    try:
        size = ports.files.info(path).size
    except OSError as error:
        if error.errno != errno.ENOENT:
            raise
        size = 0
    if size >= RUNNER_LOG_MAX_BYTES:
        ports.files.move_atomic(path, path.with_name(path.name + ".1"))
    ports.files.append(path, line + "\n")


def runner_log(ports: Ports, q: Path, text: str) -> None:
    try:
        stamp = datetime.fromtimestamp(ports.clock.now()).isoformat(timespec="seconds")
    except (OSError, OverflowError, ValueError):
        stamp = "time unknown"
    line = f"{stamp} pid={ports.pid} {' '.join(text.splitlines())}"
    for path in (q.parent / "buildq-runner.log",
                 Path(ports.env.get("TMPDIR") or "/tmp") / "codeteam-buildq-runner.log"):
        try:
            _append(ports, path, line)
            return
        except (OSError, ValueError):
            continue
    say(line)
