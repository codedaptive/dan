"""identity_refused: the check before any key that ends a session (SPEC-gortex-additions-2026-11-28, section 3).

A pid alone is never enough: by the time the loop stops a session, its pid may belong to another process. So the
pid and the birth token herdr reports now must both equal the identity the tick recorded for this start."""
from ..herdr import HerdrError
from ..team import Session


def identity_refused(rt, s: Session, rec: dict) -> str | None:
    """None when herdr's current pid and birth token for s.agent both equal rec["identity"]'s. Otherwise records
    rec["unknown_owner"] = "unknown owner: <pid>" (the pid herdr reports now, "?" when it reports none), logs it,
    and returns that text: the caller sends no key. A record with no identity (none captured, or written before
    identities were recorded and not adopted by the tick, capture_identity) is refused. The birth token is opaque and compared with ==. A herdr error leaves
    nothing to compare, so it is refused too."""
    try:
        now = rt.herdr.agent_identity(s.agent)
    except HerdrError as e:
        rt.log(f"stop {s.display}: identity: {e}")
        now = {}
    known = rec.get("identity") or {}
    pid, birth = now.get("pid"), now.get("birth")
    if pid is not None and birth is not None and pid == known.get("pid") and birth == known.get("birth"):
        return None
    owner = f"unknown owner: {'?' if pid is None else pid}"
    rec["unknown_owner"] = owner
    rt.log(f"stop {s.display}: {owner}; not the process this start recorded, so nothing sent")
    return owner
