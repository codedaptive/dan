import json

from dan.hooks.zone_guard.log import log
from dan.manifest.harness_of import harness_of
from dan.manifest.team_seats import team_seats
from dan.ports.team_session_key import team_session_key


def claude_session(ctx, payload) -> None:
    """Replace the seat's .session.json on a Claude SessionStart. Unproven input leaves the earlier record."""
    record = {
        "start_id": ctx.env.get("CODETEAM_START_ID"),
        "session_id": payload.get("session_id"),
        "transcript_path": payload.get("transcript_path"),
        "source": payload.get("source"),
    }
    if (payload.get("hook_event_name") != "SessionStart"
            or record["source"] not in ("startup", "resume", "compact", "clear")
            or not all(isinstance(value, str) and value for value in record.values())):
        return
    try:
        manifest = ctx.ports.files.read_manifest(ctx.manifest, binary=True)
        seat = team_session_key(ctx.ports.team, ctx.env)
        if not manifest or seat is None or harness_of(manifest, seat.key) != "claude":
            return
        if seat.key in (*team_seats(manifest), *(lane["name"] for lane in manifest.get("lanes", ()))):
            ctx.ports.files.write_atomic(seat.home / ".session.json", json.dumps(record))
    except (OSError, ValueError, RuntimeError, KeyError, TypeError, AttributeError) as error:
        log(ctx, "error", f"claude-session: {error}")
