from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from dan.model.errors import ProcessError
from dan.ports.landing import LandingPorts
from dan.ports.team import LandingTeam as Team
from dan.review.findings import validation_log

from .log_folder import log_folder
from .shell_path import shell_path
from .tier import ssh


def kept_log(ports: LandingPorts, team: Team, a: dict, C: str, run: Callable = ssh) -> str:
    def exists(path: str) -> bool:
        if a.get("local"):
            return ports.files.exists(Path(ports.files.expand_home(path, str(ports.home))))
        try:
            return run(ports, a, f"test -f {shell_path(path)}", timeout=60).returncode == 0
        except (OSError, ProcessError):
            return False

    return validation_log(a, C, log_folder(ports, team), exists)
