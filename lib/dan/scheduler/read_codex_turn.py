from dan.timefmt.epoch import epoch
from dan.transcripts.read_codex_rollout import read_codex_rollout
from dan.transcripts.tail import parse_lines

from .codex_turn import CodexTurn


def read_codex_turn(files, path, tail=400_000) -> CodexTurn | None:
    try:
        data = files.read_bytes(path, offset=max(0, files.info(path).size - tail))
    except OSError:
        return None
    ctx, prompt, error = 0, None, None
    for record in parse_lines(data):
        payload = record.get("payload")
        payload = payload if isinstance(payload, dict) else {}
        match record.get("type"), payload.get("type"):
            case ("compacted", _):
                ctx = 0
            case ("event_msg", "item_completed") if _compaction(payload):
                ctx = 0
            case ("event_msg", "token_count"):
                ctx = _input_tokens(payload, ctx)
            case ("event_msg", "task_complete"):
                error = _error(payload)
            case ("response_item", "message") if _codeteam_prompt(payload):
                prompt = epoch(record.get("timestamp"))
    return CodexTurn(ctx, prompt, error, read_codex_rollout(data).model)


def _input_tokens(payload: dict, ctx: int) -> int:
    info = payload.get("info")
    usage = info.get("last_token_usage") if isinstance(info, dict) else None
    if not isinstance(usage, dict):
        return ctx
    tokens = usage.get("input_tokens")
    return tokens if isinstance(tokens, int) and not isinstance(tokens, bool) else 0


def _error(payload: dict) -> str | None:
    error = payload.get("error")
    message = error.get("message") if isinstance(error, dict) else None
    return message if isinstance(message, str) else None


def _compaction(payload: dict) -> bool:
    item = payload.get("item")
    return isinstance(item, dict) and item.get("type") == "ContextCompaction"


def _codeteam_prompt(payload: dict) -> bool:
    content = payload.get("content")
    if payload.get("role") != "user" or not isinstance(content, list):
        return False
    return any(isinstance(part, dict) and part.get("type") == "input_text"
               and str(part.get("text", "")).startswith("[codeteam]") for part in content)
