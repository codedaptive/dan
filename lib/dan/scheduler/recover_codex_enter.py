"""A pending Enter whose text is no longer unsent in the composer."""
from __future__ import annotations

from typing import TYPE_CHECKING

from dan.model.team import Session

from .confirm_codex_enter import confirm_codex_enter

if TYPE_CHECKING:
    from .runtime import Runtime


def recover_codex_enter(rt: Runtime, s: Session, rec: dict, draft: str | None) -> bool:
    """True when the pending mail was settled or put back in the queue. draft is "" for an empty composer and None
    when the screen shows no composer, which never puts the mail back."""
    typed = rec.get("enter_pending")
    if not typed:
        return False
    if confirm_codex_enter(rt, s, rec, typed):
        return True
    if draft is None:
        return False
    for mid in typed["mids"]:
        rt.store.mark(mid, "queued", "no turn took its typed text", only_from="held")
    rec.setdefault("enter_unconfirmed", []).append(rec.pop("enter_pending"))
    if rec.get("first_mail_typed") in typed["mids"]:
        del rec["first_mail_typed"]
    rt.log(f"{s.display}: no turn took the text typed into its pane; "
           f"{', '.join('#%d' % m for m in typed['mids'])} back in the queue")
    return True
