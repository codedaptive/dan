"""capture_identity: the tick records the process a start put in its pane (SPEC-gortex-additions-2026-11-28,
section 3), so a later stop or mail delivery can check it is still that process (identity_refused)."""
from dan.model.errors import HerdrError
from dan.model.team import Session
from dan.model.scheduler import START_GRACE_S


def capture_identity(rt, sessions: dict[str, Session], status: dict, st: dict, now: float) -> None:
    """For each session whose record still owes an identity (Runtime.start sets identity_owed), reads herdr's pid
    and birth token for its agent. Both known and born at or after starting_at: recorded as rec["identity"], owed
    cleared. Born before the start: owed cleared, logged, nothing recorded, since that process is not this start's.
    Either unknown, or a herdr error: still owed, read again next tick. Absent for START_GRACE_S after its start:
    owed cleared, nothing recorded; it is gone before it was seen, so nothing later in that pane is this start's.
    Absent within the grace is still owed: the pane is up before Claude Code has started in it.
    A record written before identities were recorded (a starting_at, no identity, no identity_owed) of a session
    herdr shows running goes to _adopt instead: its process is recorded only when born within START_GRACE_S after
    its starting_at; otherwise it is left alone, logged, and marked unrecorded_before_change: a stop refuses it,
    and its mail is typed with a log line (typing_refused) until its next start, or recover_unknown_owner's later
    adoption of its process, clears the mark."""
    for k, s in sessions.items():
        rec = st.get(k, {})
        if status.get(k) == "absent":
            if rec.get("identity_owed") and now - (rec.get("starting_at") or 0) >= START_GRACE_S:
                rec["identity_owed"] = False
                rt.log(f"identity {s.display}: gone before it was seen; none recorded")
            continue
        if rec.get("identity_owed"):
            _capture(rt, s, rec)
        elif rec.get("starting_at") and not rec.get("identity") and "identity_owed" not in rec:
            _adopt(rt, s, rec)


def _read(rt, s):
    """herdr's {"pid", "birth"} for s's agent, or None when either is unknown or herdr errs (read again next
    tick)."""
    try:
        ident = rt.herdr.agent_identity(s.agent)
    except HerdrError as e:
        rt.log(f"identity {s.display}: {e}")
        return None
    return None if ident.get("pid") is None or ident.get("birth") is None else ident


def _capture(rt, s, rec):
    ident = _read(rt, s)
    if ident is None:
        return
    rec["identity_owed"] = False
    # The birth token is opaque everywhere else; only these window checks read it as a time.
    if float(ident["birth"]) >= rec["starting_at"]:
        rec["identity"] = ident
    else:
        rt.log(f"identity {s.display}: pid {ident['pid']} began before this start; none recorded")


def _adopt(rt, s, rec):
    """A session started before identities were recorded is adopted only when its process was born within
    START_GRACE_S of the loop's own start record: the start record and the process's birth token together tie
    the process to that start, which a pid alone never does (it may have been reused). Outside the window,
    nothing is recorded and the record is marked unrecorded_before_change (SPEC-gortex-additions-2026-11-28,
    section 3, point 7): a stop refuses it as an unknown owner, and its mail still goes through with a log line
    (typing_refused) until Runtime.start or recover_unknown_owner clears the mark. identity_owed False marks the record as looked at, so
    later ticks neither read herdr for it again nor log it again."""
    ident = _read(rt, s)
    if ident is None:
        return
    start = rec["starting_at"]
    rec["identity_owed"] = False
    if start <= float(ident["birth"]) <= start + START_GRACE_S:
        rec["identity"] = ident
        rt.log(f"identity {s.display}: pid {ident['pid']} adopted, born within {START_GRACE_S} s of its start "
               f"at {start}")
    else:
        rec["unrecorded_before_change"] = True
        rt.log(f"identity {s.display}: pid {ident['pid']} left alone: born outside {START_GRACE_S} s of its "
               f"start at {start}; a stop refuses it as an unknown owner, and its mail goes through with a log "
               f"line until its next start")
