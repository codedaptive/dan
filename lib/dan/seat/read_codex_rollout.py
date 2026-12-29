from dan.timefmt.epoch import epoch
from dan.transcripts.codex_turn import CodexTurn
from dan.transcripts.tail import parse_lines


def read_codex_rollout(data: bytes) -> CodexTurn:
    records = [(record.get("type"), _object(record.get("payload")), record.get("timestamp"))
               for record in parse_lines(data)]
    prompt, reply, error, model = _exchange(records)
    cost, quota = _spend(records)
    return CodexTurn(_context(records), prompt, error, model, reply, cost, quota, *_times(records))


def _exchange(records: list[tuple]) -> tuple[float | None, str, str | None, str | None]:
    prompt, reply, error, model = None, "", None, None
    for kind, payload, timestamp in records:
        match kind, payload:
            case "turn_context", _:
                model = _text(payload.get("model"))
            case "response_item", {"type": "message", "role": "user"}:
                reply = ""
                if any(text.startswith("[codeteam]") for text in _parts(payload, "input_text")):
                    prompt = epoch(timestamp)
            case "response_item", {"type": "message", "role": "assistant"}:
                reply = _said(payload) or reply
            case "event_msg", {"type": "task_started"}:
                reply = ""
            case "event_msg", {"type": "task_complete"}:
                error = _text(_object(payload.get("error")).get("message"))
                reply = _text(payload.get("last_agent_message")) or reply
    return prompt, reply, error, model


def _times(records: list[tuple]) -> tuple[float | None, float | None]:
    said, said_at, answer_at, turn_end_at = "", None, None, None
    for kind, payload, timestamp in records:
        match kind, payload:
            case ("event_msg", {"type": "task_started"}) | ("response_item", {"type": "message", "role": "user"}):
                said, said_at, answer_at, turn_end_at = "", None, None, None
            case "response_item", {"type": "message", "role": "assistant"} if text := _said(payload):
                said, answer_at, turn_end_at = text, None, None
                said_at = None if payload.get("phase") == "commentary" else epoch(timestamp)
            case "event_msg", {"type": "task_complete"}:
                last = _text(payload.get("last_agent_message"))
                turn_end_at = epoch(timestamp)
                answer_at = turn_end_at if last and (last != said or said_at is None) else said_at
            case "event_msg", {"type": "turn_aborted"} if (aborted_at := epoch(timestamp)) is not None:
                answer_at, turn_end_at = None, aborted_at
    return answer_at, turn_end_at


def _context(records: list[tuple]) -> int:
    context = 0
    for kind, payload, _ in records:
        match kind, payload:
            case ("compacted", _) | ("event_msg",
                                     {"type": "item_completed", "item": {"type": "ContextCompaction"}}):
                context = 0
            case "event_msg", {"type": "token_count", "info": {"last_token_usage": dict(usage)}}:
                tokens = usage.get("input_tokens")
                context = tokens if type(tokens) is int else 0
    return context


def _spend(records: list[tuple]) -> tuple[int | float | None, dict | None]:
    cost, quota = None, None
    for kind, payload, _ in records:
        match kind, payload:
            case "event_msg", {"type": "token_count"}:
                info = _object(payload.get("info"))
                if type(info.get("cost")) in (int, float):
                    cost = info["cost"]
                quota = _object(payload.get("rate_limits")) or quota
    return cost, quota


def _parts(payload: dict, kind: str) -> list[str]:
    content = payload.get("content")
    if not isinstance(content, list):
        return []
    return [part["text"] for part in content
            if isinstance(part, dict) and part.get("type") == kind and isinstance(part.get("text"), str)]


def _said(payload: dict) -> str:
    text = " ".join(_parts(payload, "output_text"))
    return text if text.strip() else ""


def _object(value: object) -> dict:
    return value if isinstance(value, dict) else {}


def _text(value: object) -> str | None:
    return value if isinstance(value, str) else None
