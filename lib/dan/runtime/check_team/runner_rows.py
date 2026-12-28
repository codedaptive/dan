from __future__ import annotations

from dan.ports.session import CheckPorts
from dan.runtime.check_team.runner_checks import runner_checks


def runner_rows(ports: CheckPorts, team: str) -> list[tuple]:
    if ports.uid is None:
        return [(None, "v5: runner checks not run (no launchd user domain on this platform)")]
    return runner_checks(team, lambda label: ports.proc.capture(
        ['launchctl', 'print', f'gui/{ports.uid}/{label}']).returncode == 0)
