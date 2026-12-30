"""A Claude seat's /clear: its conversation binding, each delivery's binding, and the delivery it cut short."""
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path

from dan.model.mail import RUNTIME
from dan.team.team_launch_history import LaunchHistory
from dan.team.team_recovery_records import queue_compaction, queue_delivery
from dan.team.team_recovery_session import recovery_session

from .recovery_evidence import _bound_transcript, assigned_terminal, latest_transcript, seat_history
from .recovery_no_turn import clear_recovery_no_turn
from .recovery_turn import interrupted_delivery, retire_delivery
from .runtime_redeliver import _episode

_WAITS = {"unrecorded": "its cleared conversation is not in its launch history",
          "contradicts": "its session record gives the newest conversation another transcript",
          "unmatched": "its session record does not match the cleared conversation",
          "unreadable": "its launch history cannot be read after a clear"}


def observe_clear(rt, key: str, rec: dict, status: str | None) -> bool:
    """Bind a conversation a clear opened, settle what the newest one cut short and report one that cannot be trusted.
    True when a delivery was cut short."""
    if status == "absent" or not _tracked(rec):
        return False
    with suppress(OSError, ValueError):
        if found := _recorded(rt, key, rec, "clear"):
            _bind(rt, key, rec, *found)
        else:
            _keep_startup(rt, key, rec)
    cut = _settle_newest(rt, key, rec)
    _report(rt, key, rec, _delivery_binding(rt, key, rec)[0])
    return cut


def submit_binding(rt, key: str, rec: dict) -> tuple[bool, dict | None]:
    """(whether to send now, the binding to send under)."""
    if observe_clear(rt, key, rec, rec.get("status")):
        return False, None
    if not _tracked(rec):
        return True, None
    why, binding = _delivery_binding(rt, key, rec)
    _report(rt, key, rec, why)
    return why is None, binding


def _settle_newest(rt, key: str, rec: dict) -> bool:
    """Settle the newest durable clear once per start and conversation, whenever it was recorded."""
    try:
        latest = seat_history(rt, key).latest_binding(Path(rt.team.manifest).stem, key, rec["start_id"])
    except (OSError, ValueError):
        return False
    if not latest or latest["kind"] != "clear":
        return False
    handled = {"start_id": rec["start_id"], "conversation_id": latest["conversation_id"]}
    if rec.get("handled_clear") == handled:
        return False
    if kind := interrupted_delivery(rt, key, rec):
        _interrupt(rt, key, rec, kind)
    rec["handled_clear"] = handled
    return bool(kind)


def _delivery_binding(rt, key: str, rec: dict) -> tuple[list | None, dict | None]:
    """(why the seat's mail must wait, the binding to send under)."""
    clear = None
    try:
        clear = _recorded(rt, key, rec, "clear")
        team = Path(rt.team.manifest).stem
        if clear and not seat_history(rt, key).binding(team, key, rec["start_id"], clear[0]):
            return ["unrecorded", clear[0]], None
        latest = latest_transcript(rt, key, rec)
        found = latest and (clear or _recorded(rt, key, rec, None))
    except (OSError, ValueError):
        known = clear or (rec.get("handled_clear") or {}).get("start_id") == rec["start_id"]
        return (["unreadable", None] if known else None), None
    return _judged(latest, found, clear) if latest else (None, None)


def _judged(latest: tuple, found: tuple | None, clear: tuple | None) -> tuple[list | None, dict | None]:
    """A clear replaying an earlier conversation sends under the newest one's own transcript. Once a clear is the newest
    binding, any other record that does not match it waits."""
    _, row, path = latest
    newest = row["conversation_id"]
    if found and found[0] == newest and row.get("transcript_path", found[1]) != found[1]:
        return ["contradicts", newest], None
    if found and (clear or found[0] == newest):
        return None, {"conversation_id": newest, "transcript_path": str(path), "cleared": row["kind"] == "clear"}
    return (["unmatched", newest] if row["kind"] == "clear" else None), None


def _report(rt, key: str, rec: dict, why: list | None) -> None:
    """Log each condition holding the seat's mail once; a trusted record or a new start resets it."""
    if why is None:
        rec.pop("clear_fault", None)
    elif rec.get("clear_fault") != (fault := [rec["start_id"], *why]):
        rec["clear_fault"] = fault
        rt.log(f"fault: {key}: {_WAITS[why[0]]}; its mail waits")


def record_sent(rt, key: str, rec: dict, msgs, delivery_id: str | None, binding: dict | None, submitted_at: float):
    """Queue the rows of an accepted tagged delivery; mail stays pending until its own turn is proven."""
    if not delivery_id:
        return
    row = {"team": Path(rt.team.manifest).stem, "seat": key, "delivery_id": delivery_id, "delivered_at": submitted_at,
           "seat_home": seat_history(rt, key).seat_home}
    ordinary = all(m["kind"] != RUNTIME for m in msgs)
    if not ordinary:
        queue_compaction(rec, **row, mid=rec["refresh_mids"][-1])
    if binding:
        queue_delivery(rec, **row, conversation_id=binding["conversation_id"],
                       transcript_path=binding["transcript_path"])
        if ordinary:
            retire_delivery(rt, key, rec)
            rec["pending_delivery"] = [*rec.get("pending_delivery", ()), {
                "start_id": rec["start_id"], "delivery_id": delivery_id, "mids": [m["id"] for m in msgs]}]


def _tracked(rec: dict) -> bool:
    return bool(rec.get("harness", "claude") == "claude" and rec.get("start_id") and assigned_terminal(rec))


def _recorded(rt, key: str, rec: dict, source: str | None) -> tuple[str, str | None] | None:
    return recovery_session(rt.files, seat_history(rt, key).seat_home, harness="claude",
                            team=Path(rt.team.manifest).stem, seat=key, start_id=rec["start_id"], source=source)


def _bind(rt, key: str, rec: dict, conversation_id: str, path: str | None) -> None:
    """A launch whose SessionStart record this clear replaced is written first, with no id."""
    if path is None:
        return
    LaunchHistory.settle(rt.files, rt.log, key, rec, superseded=True)
    seat_history(rt, key).append({
        "team": Path(rt.team.manifest).stem, "seat": key, "start_id": rec["start_id"], "kind": "clear",
        "conversation_id": conversation_id, "transcript_path": path,
        "observed_at": datetime.fromtimestamp(rt.clock.now(), timezone.utc).isoformat()})


def _keep_startup(rt, key: str, rec: dict) -> None:
    """Record the transcript of a pending startup recovery while the hooks' record still names it."""
    if not (rec.get("recovery_pending") and rec.get("delivery_id")):
        return
    bound = _bound_transcript(rt, key, rec, startup=True)
    if bound and bound[1].get("delivery_id") == rec["delivery_id"]:
        history, launch, path = bound
        history.append({"team": launch["team"], "seat": key, "start_id": rec["start_id"], "kind": "delivery",
                        "delivery_id": rec["delivery_id"], "delivered_at": launch["started_at"],
                        "conversation_id": launch["conversation_id"], "transcript_path": str(path)})


def _interrupt(rt, key: str, rec: dict, kind: str) -> None:
    """Never type the interrupted delivery again; hold the seat's mail in the ordinary no-turn episode."""
    if kind == "startup":
        rec["recovery_pending"] = False
    elif kind == "compaction":
        rec.pop("recovery_compaction", None)
        rec.pop("refresh_mids", None)
    rec.pop("pending_delivery", None)
    rec.update({"awaiting_turn": False, "last_mid": None, "last_mids": [], "startup_mids": []})
    logged = clear_recovery_no_turn(rec, kind)
    episode = rec.get("no_turn")
    if episode and ("recovery" not in episode or episode.get("ordinary")):
        return
    rec["no_turn"] = _episode(rt, rec)
    if not logged:
        rt.log(f"fault: {key}: its conversation was cleared before the delivered turn completed; "
               "it is not typed again, and its mail waits until something changes for it")
