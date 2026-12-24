from pathlib import Path

from dan.landing.checks import record
from dan.ports.landing import LandingPorts


def head_before_check(ports: LandingPorts, top: Path) -> str | RuntimeError:
    try:
        return record.git_stdout(ports, top, "rev-parse", "HEAD")
    except RuntimeError as error:
        return error
