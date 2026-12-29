"""Mail whose typed text reached Codex: delivered, and its typing record forgotten."""
from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.team import Session

from .record_delivery import record_delivery

if TYPE_CHECKING:
    from .runtime import Runtime


def settle_codex_enter(rt: Runtime, s: Session, rec: dict, typed: dict, note: str) -> None:
    if rec.get("enter_pending") == typed:
        del rec["enter_pending"]
    else:
        rec["enter_unconfirmed"].remove(typed)
    msgs = [m for m in map(rt.store.get, typed["mids"]) if m and m["state"] in ("held", "queued")]
    if not msgs:
        return
    rt.store.settle_held(s.key, typed["mids"], note)
    for m in msgs:
        rt.store.mark(m["id"], "delivered", only_from="queued")
    record_delivery(rt, s, rec, msgs, typed["text"])
