from errno import ENOENT

from dan.buildq.read_json import read_json
from dan.landing.land_files import STOPPED_FILE
from dan.ports.landing import LandingPorts

_LOG = "queue-run.log"
_STOP = "landing queue stopped"


def queue_stop(ports: LandingPorts, team) -> dict:
    """Whether the landing queue is stopped, with the stop record and the queue log's last stop line."""
    stopped, log = team.dir / STOPPED_FILE, team.dir / _LOG
    record = read_json(ports.files, stopped)
    try:
        text = ports.files.read_text(log, errors="replace")
        logged_at = ports.files.info(log).mtime
    except OSError as exc:
        if exc.errno != ENOENT:
            raise
        text, logged_at = "", None
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return {
        "stopped": ports.files.exists(stopped),
        "record": record if isinstance(record, dict) else None,
        "stop_line": next((line for line in reversed(lines) if _STOP in line), None),
        "stop_line_last": bool(lines) and _STOP in lines[-1],
        "logged_at": logged_at,
    }
