"""Runtime's recovery turns: a seat's mail waits until the turn after a start or a compaction is proven complete."""
from dan.model.mail import RUNTIME
from dan.model.scheduler import START_GRACE_S
from dan.policy.at_input import AT_INPUT

from .last_mids import last_mids
from .recovery_evidence import _readable, _sent_transcript, delivered_turn, record_turn_start, recovery_evidence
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


def interrupted_delivery(rt, key: str, rec: dict) -> str | None:
    """The kind of delivery still waiting for its turn that its own transcript does not prove complete."""
    if rec.get("recovery_pending"):
        return None if _completed(recovery_evidence(rt, key, rec)) else "startup"
    if (line := _unproven_line(rt, rec)) and (not line[1] or line[1]["start_id"] == rec["start_id"]):
        return None if line[1] and _completed(recovery_evidence(rt, key, rec, line[1])) else "compaction"
    return _interrupted_mail(rt, key, rec)


def _interrupted_mail(rt, key: str, rec: dict) -> str | None:
    proven = retire_delivery(rt, key, rec)
    waiting = any(sent["start_id"] == rec["start_id"] for sent in rec.get("pending_delivery", ()))
    unseen = rec.get("awaiting_turn") and any(
        mid not in proven and (m := rt.store.get(mid)) and m["kind"] != RUNTIME for mid in last_mids(rec))
    return "ordinary" if waiting or unseen else None


def retire_delivery(rt, key: str, rec: dict) -> set[int]:
    """Forget this start's pending mail proven complete by its own turn or a resend's; the mids proven."""
    if not (rec.get("pending_delivery") and _readable(rt, rec)):
        return set()
    waiting, proven = [], set()
    for sent in (entry for entry in rec["pending_delivery"] if entry["start_id"] == rec["start_id"]):
        if _sent_completed(rt, key, rec, sent["delivery_id"]):
            proven.update(sent["mids"])
        else:
            waiting.append(sent)
    rec["pending_delivery"] = [sent for sent in waiting if not set(sent["mids"]) <= proven]
    return proven


def _sent_completed(rt, key: str, rec: dict, delivery_id: str) -> bool:
    try:
        bound = _sent_transcript(rt, key, rec, delivery_id)
        return bool(bound) and _completed(delivered_turn(rt, bound[2], delivery_id))
    except (OSError, ValueError):
        return False


def _completed(evidence: tuple | None) -> bool:
    return bool(evidence) and evidence[0] == "completed"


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
