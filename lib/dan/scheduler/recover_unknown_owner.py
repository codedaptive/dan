"""recover_unknown_owner: the tick looks once at a seat whose owner has been unknown for UNKNOWN_OWNER_RECOVER_S,
adopts its process when the command line shows it is this seat's Claude Code, and otherwise tells the orchestrator
(no NOTE when the seat is the orchestrator) and the creator."""
import os
from types import SimpleNamespace

from dan.manifest.seats import loop_seat_name as seat_name
from dan.model.errors import HerdrError
from dan.model.team import Session
from dan.paths.new_stored_names import NEW_STORED

# Identity refusals lasting 10 minutes are not a start still settling (capture_identity reads a start's process
# within START_GRACE_S), so the process in the pane is looked at once, by its command line.
UNKNOWN_OWNER_RECOVER_S = 600

# The flags whose next argument names the Claude Code conversation the process runs.
SID_FLAGS = ("--session-id", "--resume")


def recover_unknown_owner(rt, sessions: dict[str, Session], status: dict, st: dict, now: float) -> None:
    """For each seat herdr shows running whose unknown-owner episode began UNKNOWN_OWNER_RECOVER_S or more ago and
    has not been looked at: reads the pane's process and marks the episode looked at (unknown_owner_checked).
    A herdr error is logged and leaves the episode unmarked, so the next tick reads it again."""
    for k, s in sessions.items():
        rec = st.get(k, {})
        since = rec.get("unknown_owner_since")
        if (status.get(k) == "absent" or not rec.get("unknown_owner") or since is None
                or now - since < UNKNOWN_OWNER_RECOVER_S or rec.get("unknown_owner_checked") == since):
            continue
        try:
            proc = rt.herdr.agent_process(s.agent)
        except HerdrError as e:
            rt.log(f"unknown owner {s.display}: {e}")
            continue
        rec["unknown_owner_checked"] = since
        how = _match(proc, rec, s)
        if how:
            _adopt(rt, s, rec, proc, how)
        else:
            _tell(rt, s, rec, int((now - since) // 60))


def _match(proc: dict, rec: dict, s: Session) -> str | None:
    """How proc's command line ties it to this seat (the flag and its value), or None when it does not: it must be
    claude with a known pid and birth, run with this seat's current or an earlier sid, or with its display name."""
    argv = proc.get("argv") or []
    if proc.get("pid") is None or proc.get("birth") is None or not argv or os.path.basename(argv[0]) != "claude":
        return None
    sids = {rec.get("sid")} | {e.get("sid") for e in rec.get("earlier_sids") or []}
    sids.discard(None)
    for flag, value in zip(argv[1:], argv[2:]):
        if (flag in SID_FLAGS and value in sids) or (flag == "--name" and value == s.display):
            return f"{flag} {value}"
    return None


def _adopt(rt, s: Session, rec: dict, proc: dict, how: str) -> None:
    rec.update({"identity": {"pid": proc["pid"], "birth": proc["birth"]}, "identity_owed": False,
                "unrecorded_before_change": None, "unknown_owner": None, "unknown_owner_since": None,
                "stop_retry_at": None, "stop_refusals": 0})
    rt.log(f"unknown owner {s.display}: pid {proc['pid']} adopted, its command line has {how}")


def _tell(rt, s: Session, rec: dict, mins: int) -> None:
    text = (f"{s.display}: {rec['unknown_owner']} for {mins} min; its process is not this seat's Claude Code, "
            f"so the loop leaves it alone. Look at it with: herdr agent read {s.agent} "
            f"(HERDR_SESSION={rt.team.herdr_session}).")
    if s.key != "orc":
        rt.store.add("general", NEW_STORED.sender, "NOTE", seat_name(rt.team.data.manifest, "orchestrator"), "orc", text)
    rt.creator_sender(rt.team, SimpleNamespace(sender=NEW_STORED.sender), "NOTE", "creator", text)
    rt.log(f"unknown owner: {text}")
