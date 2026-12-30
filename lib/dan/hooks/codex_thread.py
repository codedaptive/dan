"""Record a Codex seat's thread on SessionStart, in the seat folder where the launcher reads it."""
import json

from dan.hooks.zone_guard.log import log
from dan.ports.team_session_key import team_session_key


def codex_thread(ctx) -> None:
    payload = json.loads(ctx.stdin.read())
    if not payload.get("session_id"):
        log(ctx, "error", "codex-thread: missing session_id")
        return
    record = {"harness": "codex", "thread_id": payload["session_id"], "source": payload.get("source")}
    if payload.get("transcript_path"):
        record["rollout"] = payload["transcript_path"]
    if start_id := ctx.env.get("CODETEAM_START_ID"):
        record["start_id"] = start_id
    folder = team_session_key(ctx.ports.team, ctx.env).home
    ctx.ports.files.ensure_folder(folder)
    ctx.ports.files.write(folder / ".thread.json", json.dumps(record))
