"""typing_refused: the identity check before the loop types mail into a session's pane
(SPEC-gortex-additions-2026-11-28, section 3).

It is identity_refused with the one exception section 3 point 7 makes: a session started before identities were
recorded still gets its messages, with a log line each time, until its next start or recover_unknown_owner records
its identity."""
from dan.model.team import Session

from .identity_refused import identity_refused


def typing_refused(rt, s: Session, rec: dict, what: str) -> str | None:
    """None, logged, for a record with no identity written before identities were recorded: a record with a
    starting_at and no identity_owed key, or one capture_identity left alone (unrecorded_before_change); no
    unknown_owner is written for it. Any other record, one with no starting_at included, goes to
    identity_refused, whose answer is returned: None to type, or the unknown-owner text to send nothing. `what`
    begins the log line ("deliver")."""
    if (not rec.get("identity") and rec.get("starting_at")
            and ("identity_owed" not in rec or rec.get("unrecorded_before_change"))):
        rt.log(f"{what} {s.display}: no recorded identity (a session from before identities were recorded); "
               "typed anyway until its next start")
        return None
    return identity_refused(rt, s, rec, what=what)
