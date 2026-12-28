from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.seats import loop_seat_name
from dan.paths.fault_log import fault_log_path
from dan.team.record_seat_fault import record_seat_fault

from .orc_send import orc_send

if TYPE_CHECKING:
    from .runtime import Runtime


def agents_unchecked_fault(rt: Runtime, sessions: dict, st: dict) -> None:
    for k, s in sessions.items():
        rec = st.get(k) or {}
        mark = rec.pop("agents_unchecked", None)
        if mark is None or mark != rec.get("starting_at"):
            continue
        home = rt.ports.child_env().get("HOME")
        record_seat_fault(rt.files, rt.clock, fault_log_path(home) if home else None, reason="codex-agents-unchecked",
                          folder=str(s.cwd), log=rt.log, who=s.display,
                          orchestrator=loop_seat_name(rt.team.data.manifest, "orchestrator"), send=orc_send(rt))
