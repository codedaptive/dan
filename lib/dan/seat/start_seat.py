from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.herdr_labels import herdr_labels
from dan.seat.seat_labels import seat_labels

if TYPE_CHECKING:
    from dan.ports.terminals import Terminals


def start_seat(
    terminals: Terminals,
    agent_name: str,
    folder: str,
    launch_script: str,
    team: str,
    zone: str,
    tab: str,
) -> str:
    return terminals.run(
        agent_name,
        folder,
        ["bash", launch_script],
        labels={
            **seat_labels(team, agent_name),
            "dan.zone": zone,
            **herdr_labels(team, tab),
        },
    ).address
