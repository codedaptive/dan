import json

from dan.hooks.review_record.codex_task import codex_task
from dan.hooks.review_record.response_text import response_text
from dan.hooks.subagent_tail_bytes import SUBAGENT_TAIL_BYTES

_FINAL_ANSWER = ("response_item", "message", "assistant", "final_answer")


def codex_review(ctx, hook) -> tuple[str, str, str]:
    """A Codex reviewer's answer, unit and review kind, read from its SubagentStop event."""
    path = hook.get("agent_transcript_path")
    text = hook.get("last_assistant_message") or (_final_answer(ctx, path) if path else "")
    return (text, *codex_task(_first_line(ctx, path) if path else ""))


def _final_answer(ctx, path) -> str:
    for line in reversed(ctx.read_tail(path, SUBAGENT_TAIL_BYTES) or []):
        try:
            record = json.loads(line)
        except ValueError:
            continue
        payload = record.get("payload") if isinstance(record, dict) else None
        if isinstance(payload, dict) and (record.get("type"), payload.get("type"), payload.get("role"),
                                          payload.get("phase")) == _FINAL_ANSWER:
            return response_text(payload.get("content"))
    return ""


def _first_line(ctx, path) -> str:
    try:
        return next(ctx.ports.files.binary_lines(path), b"").decode("utf-8", "ignore")
    except OSError:
        return ""
