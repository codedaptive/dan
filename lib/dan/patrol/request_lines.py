"""request_lines: the request age, landing refusal and held-on-purpose patrol lines."""
from __future__ import annotations

from typing import TYPE_CHECKING

from .parked_lines import parked_lines
from .queue_refusals import queue_refusals
from .request_age_lines import request_age_lines

if TYPE_CHECKING:
    from dan.ports.patrol import PatrolPorts


def request_lines(ports: PatrolPorts, team, t, records, st, now, held) -> list[str]:
    lines = request_age_lines(ports.files, t.root / "land", records, st, now, held)
    try:
        lines += queue_refusals(ports.files, t.root / "land", now)
    except Exception:
        pass
    try:
        lines += parked_lines(ports.files, ports.clock, team.dir, records, now)
    except Exception:
        pass
    return lines
