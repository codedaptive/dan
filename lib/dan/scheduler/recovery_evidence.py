"""Turn proof, read only from the transcript bound to the seat's current start."""
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dan.team.team_launch_history import LaunchHistory
from dan.team.team_recovery_records import is_text
from dan.team.team_recovery_session import recovery_session

_START_SOURCES = {"start": "startup", "resume": "resume"}
_AFTER = timedelta(microseconds=1)


def assigned_terminal(rec: dict) -> bool:
    """Whether the record's terminal is the one recorded for its current start."""
    starting_at = rec.get("starting_at")
    return bool(rec.get("address")) and starting_at is not None and rec.get("started_at") == starting_at


def recovery_evidence(rt, key: str, rec: dict,
                      compaction: dict | None = None) -> tuple[str, float | None] | None:
    """(status, turn start) of the turn carrying the delivery id of this start, or of a `compaction` marker.

    The turn start is given for a completed turn alone, and its time does not bound the proof. A completed turn
    that ended on an API error has the status "api_error". None: there is no reader, no transcript this start may
    read, or no delivery id recorded for that delivery.
    """
    if not _readable(rt, rec):
        return None
    try:
        delivery = _delivery_transcript(rt, key, rec, compaction)
        if not delivery:
            return None
        path, delivery_id = delivery
        evidence = rt.turn_evidence(rt.files.read_bytes(path), delivery_id=delivery_id)
    except (OSError, ValueError):
        return None
    if evidence.status != "completed":
        return evidence.status, None
    if evidence.api_error:
        return "api_error", None
    if not _aware(evidence.turn_started_at):
        return "none", None
    return "completed", evidence.turn_started_at.timestamp()


def record_verified_turn_start(rt, key: str, rec: dict) -> None:
    """Advance the last completed turn's start to the newest completed turn of the bound conversation that began
    after it, within the current launch."""
    if not _readable(rt, rec):
        return
    try:
        bound = _bound_transcript(rt, key, rec, startup=False)
        if not bound:
            return
        _, launch, path = bound
        since = datetime.fromisoformat(launch["started_at"])
        if last := rec.get("last_completed_turn_started_at"):
            since = max(since, datetime.fromtimestamp(last, timezone.utc) + _AFTER)
        data = rt.files.read_bytes(path)
        while (turn := rt.turn_evidence(data, since=since)).status != "none" and _starts_since(turn, since):
            if turn.status == "completed":
                record_turn_start(rec, turn.turn_started_at.timestamp())
            since = turn.turn_started_at + _AFTER
    except (OSError, ValueError):
        return


def record_turn_start(rec: dict, started_at: float) -> None:
    rec["last_completed_turn_started_at"] = max(rec.get("last_completed_turn_started_at") or 0, started_at)


def _readable(rt, rec: dict) -> bool:
    return bool(rec.get("start_id") and assigned_terminal(rec) and rt.turn_evidence)


def _aware(started: datetime | None) -> bool:
    return started is not None and started.utcoffset() is not None


def _starts_since(evidence, since: datetime) -> bool:
    return _aware(evidence.turn_started_at) and evidence.turn_started_at >= since


def _delivery_transcript(rt, key: str, rec: dict, compaction: dict | None) -> tuple[Path, str] | None:
    """The bound transcript and the delivery id to find in it, when the launch history records that id for this
    start, or for this compaction of it."""
    bound = _bound_transcript(rt, key, rec, startup=compaction is None)
    delivery_id = (rec if compaction is None else compaction).get("delivery_id")
    if not (bound and is_text(delivery_id)):
        return None
    history, launch, path = bound
    if compaction is None:
        recorded = launch.get("delivery_id") == delivery_id
    else:
        recorded = history.compaction(launch["team"], key, rec["start_id"], delivery_id)
    return (path, delivery_id) if recorded else None


def _bound_transcript(rt, key: str, rec: dict, *, startup: bool) -> tuple[LaunchHistory, dict, Path] | None:
    """The launch history, this start's launch and its transcript, when that launch and the hooks' record name one
    conversation.

    A `startup` proof takes a Claude record of this launch's own SessionStart source alone.
    """
    home = rt.team.ports.seats.launch_target(rt.team.team_json(), key).session_dir
    team, start_id = Path(rt.team.manifest).stem, rec["start_id"]
    history = LaunchHistory(rt.files, home)
    launch = history.current(team, key, start_id)
    if not launch or not launch["conversation_id"]:
        return None
    found = recovery_session(rt.files, home, harness=rec.get("harness", "claude"), team=team, seat=key,
                             start_id=start_id, source=_START_SOURCES[launch["kind"]] if startup else None)
    if not found or found[0] != launch["conversation_id"] or found[1] is None:
        return None
    return history, launch, Path(found[1])
