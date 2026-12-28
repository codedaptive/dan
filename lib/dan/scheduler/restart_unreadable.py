from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from dan.failures.append_fault import append_fault
from dan.failures.bounded_lock import bounded_lock
from dan.failures.raise_repeated_fault import raise_repeated_fault
from dan.manifest.seats import loop_seat_name
from dan.model.worktree_team import worktree_team
from dan.paths.fault_log import fault_log_path
from dan.team.fault_log_tool import FAULT_LOG_TOOL, FAULT_LOG_VERSION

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
    if not home:
        rt.log(f"{key}: could not record restart fault: HOME is unset")
        return
    path = fault_log_path(home)
    folder = str(rt.team.dir)
    team = worktree_team(folder)
    try:
        rt.files.ensure_folder(Path(path).parent)
        with bounded_lock(rt.files, rt.clock, f"{path}.lock", log=path,
                          orchestrator=orchestrator, team=team, send=send):
            append_fault(rt.files, rt.clock, path, tool=FAULT_LOG_TOOL, version=FAULT_LOG_VERSION,
                         reason=text, folder=folder, minutes_lost=0.0)
            raise_repeated_fault(rt.files, rt.clock, path, text, orchestrator, send,
                                 tool=FAULT_LOG_TOOL, team=team)
    except OSError as exc:
        rt.log(f"{key}: could not record restart fault: {exc}")
