from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.seats import loop_seat_name
from dan.paths.fault_log import fault_log_path
from dan.team.record_seat_fault import record_seat_fault

from .orc_send import orc_send

if TYPE_CHECKING:
    from .runtime import Runtime


def restart_unreadable(rt: Runtime, key: str, rec: dict, reason: str) -> None:
    if rec.get("stop_screen_hold") != "unreadable":
        rec.pop("restart_unreadable_reported", None)
        return
    if reason != "asked" or rec.get("restart_unreadable_reported"):
        return
    rec["restart_unreadable_reported"] = True
    text = f"{key}: restart past its deadline held because the screen is unreadable; no /exit sent"
    rt.log(text)
    orchestrator = loop_seat_name(rt.team.data.manifest, "orchestrator")
    send = orc_send(rt)
    send(orchestrator, text)
    home = rt.ports.child_env().get("HOME")
    record_seat_fault(rt.files, rt.clock, fault_log_path(home) if home else None, reason=text,
                      folder=str(rt.team.dir), log=rt.log, who=key, orchestrator=orchestrator,
                      send=send, label="restart")
