from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from dan.manifest.seats import loop_seat_name
from dan.model.team import Session
from dan.paths.fault_log import fault_log_path
from dan.team.record_seat_fault import record_seat_fault

from .orc_send import orc_send
from .screen_for_seat import screen_for_seat

if TYPE_CHECKING:
    from .runtime import Runtime


def trust_prompt_held(rt: Runtime, s: Session, rec: dict, read: Callable[[], str | None]) -> bool:
    trust_prompt = getattr(screen_for_seat(rt, s), "trust_prompt", None)
    if trust_prompt is None:
        return False
    text = read()
    if not text or not trust_prompt(text):
        rec.pop("trust_noted", None)
        return False
    if not rec.get("trust_noted"):
        home = rt.ports.child_env().get("HOME")
        record_seat_fault(rt.files, rt.clock, fault_log_path(home) if home else None, reason="codex-trust-prompt",
                          folder=str(s.cwd), log=rt.log, who=s.display,
                          orchestrator=loop_seat_name(rt.team.data.manifest, "orchestrator"), send=orc_send(rt))
        rt.log(f"{s.display}: waits at a Codex trust prompt for the approval step; no key sent")
        rec["trust_noted"] = True
    return True
