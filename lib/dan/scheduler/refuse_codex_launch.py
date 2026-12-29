"""A seat that must not start."""
from __future__ import annotations

from typing import TYPE_CHECKING

from dan.manifest.seats import loop_seat_name
from dan.model.team import Session
from dan.paths.fault_log import fault_log_path
from dan.team.record_seat_fault import record_seat_fault

from .orc_send import orc_send

if TYPE_CHECKING:
    from .runtime import Runtime


def refuse_codex_launch(rt: Runtime, s: Session, rec: dict, reason: str, what: str = "Codex launch") -> None:
    """Record the fault and log the refusal, once for as long as `rec` holds the same reason."""
    if rec.get("codex_launch_refused") == reason:
        return
    home = rt.ports.child_env().get("HOME")
    record_seat_fault(
        rt.files, rt.clock, fault_log_path(home) if home else None, reason=reason, folder=str(s.cwd), log=rt.log,
        who=s.display, orchestrator=loop_seat_name(rt.team.data.manifest, "orchestrator"), send=orc_send(rt))
    rt.log(f"{s.display}: not started; {what} refused ({reason})")
    rec["codex_launch_refused"] = reason
