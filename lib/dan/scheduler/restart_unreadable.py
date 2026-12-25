from __future__ import annotations

from typing import TYPE_CHECKING

from dan.failures.append_fault import append_fault
from dan.manifest.seats import loop_seat_name as seat_name
from dan.paths.fault_log import fault_log_path
from dan.paths.new_stored_names import NEW_STORED

from .fault_log_tool import FAULT_LOG_TOOL, FAULT_LOG_VERSION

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
    rt.store.add("general", NEW_STORED.sender, "NOTE", seat_name(rt.team.data.manifest, "orchestrator"), "orc", text)
    home = rt.ports.child_env().get("HOME")
    if not home:
        rt.log(f"{key}: could not record restart fault: HOME is unset")
        return
    try:
        append_fault(rt.files, rt.clock, fault_log_path(home), tool=FAULT_LOG_TOOL, version=FAULT_LOG_VERSION,
                     reason=text, folder=str(rt.team.dir), minutes_lost=0.0)
    except OSError as exc:
        rt.log(f"{key}: could not record restart fault: {exc}")
