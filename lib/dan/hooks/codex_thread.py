"""Record a Codex seat's thread on SessionStart, beside the seat's context record."""
import json


def codex_thread(ctx) -> None:
    payload = json.loads(ctx.stdin.read())
    if not payload.get("session_id"):
        return
    record = ctx.CONTEXT_STATE.with_suffix(".thread.json")
    ctx.ports.files.ensure_folder(record.parent)
    ctx.ports.files.write(record, json.dumps(
        {"harness": "codex", "thread_id": payload["session_id"], "source": payload.get("source")}))
