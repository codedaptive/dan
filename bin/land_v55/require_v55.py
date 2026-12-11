from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


def require_v55(command: str, team: Team) -> None:
    if not team.v55:
        host.die(f"{command} needs [land] v55")
