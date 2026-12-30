"""Runtime's recovery turns: a seat's mail waits until the turn after a start or a compaction is proven complete."""
from dan.model.scheduler import START_GRACE_S
from dan.policy.at_input import AT_INPUT

from .last_mids import last_mids
from .recovery_evidence import record_turn_start, recovery_evidence
from .recovery_no_turn import _recovery_kinds, clear_recovery_no_turn, recovery_no_turn
from .refresh_in_progress import tracked_recovery


def recovery_turn(rt, key: str, rec: dict, status: str, now: float) -> None:
    """Only a completed turn carrying this start's delivery id in the transcript bound to it proves the start.

    Without that proof once the start grace is over, the seat's mail is held, so no mail starts it again. A turn
    that ended on an API error is a failed recovery, and the mail is held at once.
    """
    evidence = recovery_evidence(rt, key, rec)
    outcome = evidence[0] if evidence else None
    if outcome == "completed":
        _complete_startup(rt, key, rec, evidence[1])
    elif outcome == "api_error":
        rec["recovery_failed"] = "api_error"
        recovery_no_turn(rt, key, rec, "startup",
                         "the recovery turn of its start ended on an API error; its mail waits until one completes",
                         now)
    elif (not rec.get("no_turn") and now - rec["starting_at"] >= START_GRACE_S
          and (status == "absent" or status in AT_INPUT)):
        recovery_no_turn(rt, key, rec, "startup",
                         "no completed recovery turn since its start; its mail waits until one completes", now)


def compaction_recovery(rt, key: str, rec: dict, status: str, now: float) -> None:
    """Only the bound transcript proves the turn of a delivered recovery line.

    Without that proof the compaction episode opens once the turn is known to be aborted or to have ended on an API
    error, or the line or the terminal shows that no turn is still to come. Until then the refresh tracker holds the
    mail.
    """
    if not (line := _unproven_line(rt, rec)):
        return
    mid, marker, state = line
    evidence = _line_evidence(rt, key, rec, marker, state)
    outcome = evidence[0] if evidence else None
    if outcome == "completed":
        _complete_compaction(rt, key, rec, evidence[1])
    elif outcome in ("aborted", "api_error") or _turn_over(rec, status, state):
        if outcome == "api_error":
            rec["recovery_failed"] = "api_error"
        why = {"aborted": "was aborted", "api_error": "ended on an API error"}.get(outcome, "is not proven complete")
        recovery_no_turn(rt, key, rec, "compaction",
                         f"the turn of recovery line #{mid} after compaction {why}; its mail waits", now)


def _unproven_line(rt, rec: dict) -> tuple[int, dict | None, str | None] | None:
    """(mid, delivery record, state) of the recovery line that needs proof.

    rec["recovery_compaction"] is the delivery record. Without one, a delivered, held or dropped line can never be
    proven, and a queued line is left to ordinary delivery.
    """
    marker = rec.get("recovery_compaction")
    if not marker and not tracked_recovery(rt, rec):
        return None
    mid = marker["mid"] if marker else rec["refresh_mids"][-1]
    state = (rt.store.get(mid) or {}).get("state")
    ordinary = state == "queued" if marker else state not in ("delivered", "held", "dropped")
    return None if ordinary else (mid, marker, state)


def _line_evidence(rt, key: str, rec: dict, marker: dict | None, state: str | None) -> tuple | None:
    if not (marker and state == "delivered" and _names_current_line(rt, rec, marker)):
        return None
    return recovery_evidence(rt, key, rec, marker)


def _names_current_line(rt, rec: dict, marker: dict) -> bool:
    """Whether the delivery record is this start's, of the last tracked recovery line, with no other prompt awaited.

    Redelivery clears the awaited prompt; the line then stays provable only while its compaction episode is open.
    """
    mid, awaited = marker["mid"], last_mids(rec)
    return (marker["start_id"] == rec.get("start_id") and tracked_recovery(rt, rec) and rec["refresh_mids"][-1] == mid
            and (mid in awaited or (not awaited and "compaction" in _recovery_kinds(rec))))


def _turn_over(rec: dict, status: str, state: str | None) -> bool:
    """A refused or dropped line, an absent terminal, or one at its input with no prompt still awaited."""
    return (state in ("held", "dropped") or status == "absent"
            or (status in AT_INPUT and not rec.get("awaiting_turn")))


def _complete_startup(rt, key: str, rec: dict, started_at: float) -> None:
    record_turn_start(rec, started_at)
    rec["recovery_pending"] = False
    rec.pop("recovery_failed", None)
    if clear_recovery_no_turn(rec, "startup") and "no_turn" not in rec:
        rt.store.release(key, "released: recovery turn completed")
        rt.log(f"{key}: no-turn episode over: recovery turn completed")


def _complete_compaction(rt, key: str, rec: dict, started_at: float) -> None:
    record_turn_start(rec, started_at)
    del rec["recovery_compaction"], rec["refresh_mids"]
    rec["awaiting_turn"] = False
    rec.pop("recovery_failed", None)
    if clear_recovery_no_turn(rec, "compaction") and "no_turn" not in rec:
        rt.log(f"{key}: no-turn episode over: compaction recovery turn completed")
