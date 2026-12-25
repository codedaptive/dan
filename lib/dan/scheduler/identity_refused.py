"""identity_refused: the check before any key that ends a session, before a permission prompt's No, and, through
typing_refused, before mail is typed into a session's pane (SPEC-gortex-additions-2026-11-28, section 3).

A pid alone is never enough: by the time the loop stops a session or types into its pane, its pid may belong to
another process. So the pid and the birth token herdr reports now must both equal the identity the tick recorded
for this start."""
from dan.model.errors import HerdrError
from dan.model.team import Session

from .recorded_address import recorded_address


def identity_refused(rt, s: Session, rec: dict, what: str = "stop") -> str | None:
    """None, with herdr not asked, when rec names a live terminal address: the address is that run's identity. For
    any other seat, None when herdr's current pid and birth token for s.agent both equal rec["identity"]'s. Otherwise records
    rec["unknown_owner"] = "unknown owner: <pid>" (the pid herdr reports now, "?" when it reports none), logs it,
    and returns that text: the caller sends no key and types no text. A record with no identity (none captured, or written before
    identities were recorded and not adopted by the tick, capture_identity) is refused; typing_refused lets mail
    through to such a record from before identities were recorded before it calls this. The birth token
    is opaque and compared with ==. A herdr error leaves nothing to compare, so it is refused too. `what` begins
    both log lines: the action the check guards ("stop", "deliver", "permission prompt").
    The first refusal of an episode records when it began (rec["unknown_owner_since"], kept by later refusals);
    a match ends the episode, clearing unknown_owner, unknown_owner_since and the stop backoff (stop_retry_at,
    stop_refusals; Runtime.stop)."""
    if recorded_address(rec) is not None:
        return None
    try:
        now = rt.herdr.agent_identity(s.agent)
    except HerdrError as e:
        rt.log(f"{what} {s.display}: identity: {e}")
        now = {}
    known = rec.get("identity") or {}
    pid, birth = now.get("pid"), now.get("birth")
    if pid is not None and birth is not None and pid == known.get("pid") and birth == known.get("birth"):
        # Written only when an episode is open, so a record that always matched stays as it was.
        if any(rec.get(f) for f in ("unknown_owner", "unknown_owner_since", "stop_retry_at", "stop_refusals")):
            rec.update(unknown_owner=None, unknown_owner_since=None, stop_retry_at=None, stop_refusals=0)
        return None
    owner = f"unknown owner: {'?' if pid is None else pid}"
    rec["unknown_owner"] = owner
    if not rec.get("unknown_owner_since"):
        rec["unknown_owner_since"] = rt.clock.now()
    rt.log(f"{what} {s.display}: {owner}; not the process this start recorded, so nothing sent")
    return owner
