from __future__ import annotations

from typing import TYPE_CHECKING

from dan.policy.lane_session import lane_session
from dan.policy.read_budget import ReadBudget

from .lane_lines import lane_lines
from .lane_read_cost import lane_read_cost

if TYPE_CHECKING:
    from dan.ports.patrol import PatrolPorts


def judge_lanes(ports: PatrolPorts, t, lanes: dict, held: frozenset, status: dict, st: dict, pending: dict,
                wake_mail: dict, now: float, idle_min: float, records: list, retired: frozenset,
                reads: dict | None, judged: dict, charged: set[str]) -> list[str] | None:
    """Charge changed helpers once per round. Keep the charged signatures pending until the lane finishes;
    reuse its lines while status and waiting mail match. None on deferral."""
    deferred = ReadBudget.deferred(reads)
    flags = []
    for n, r in sorted(lanes.items()):
        if n in held:
            continue
        key = status.get(n), pending.get(n), tuple(wake_mail.get(n, ()))
        previous, lines, update = judged.get(n, (None, [], {}))
        if previous == key:
            flags += lines
            continue
        with ReadBudget.judgment(reads):
            if n not in charged:
                cost, update = lane_read_cost(ports.files, lane_session(st, n), reads)
                if not ReadBudget.charge(reads, cost):
                    continue
                charged.add(n)
            before = ReadBudget.deferred(reads)
            lines = lane_lines(ports, t, n, r, status, st, pending, now, idle_min, records=records,
                               wake_mail=wake_mail, retired=retired, reads=reads)
        if ReadBudget.deferred(reads) != before:
            judged[n] = None, [], update
            continue
        if reads is not None:
            reads.update(update)
        judged[n] = key, lines, {}
        flags += lines
    return None if ReadBudget.deferred(reads) > deferred else flags
