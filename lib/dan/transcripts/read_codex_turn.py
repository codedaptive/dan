import json

from dan.transcripts._codex_payloads import _codex_payloads
from dan.transcripts.codex_tool_call import CodexToolCall
from dan.transcripts.codex_turn import CodexTurn


def read_codex_turn(data: bytes) -> CodexTurn:
    context_tokens: int | None = None
    reply = ""
    tool_calls: list[CodexToolCall] = []
    for kind, payload in _codex_payloads(data):
        match kind, payload:
            case "token_count", {"info": {"last_token_usage": {"total_tokens": int(tokens)}}} \
                    if not isinstance(tokens, bool):
                context_tokens = tokens
            case "response_item", {"type": "message", "role": "user"}:
                reply = ""
                tool_calls = []
            case "response_item", {"type": "message", "role": "assistant", "content": list(content)}:
                reply = _output_text(content) or reply
            case "response_item", {"type": "function_call" | "custom_tool_call", "name": str(name)}:
                tool_calls.append(_tool_call(name, payload))
    return CodexTurn(context_tokens, reply, tuple(tool_calls))


def _output_text(content: list) -> str:
    texts = []
    for part in content:
        match part:
            case {"type": "output_text", "text": str(text)}:
                texts.append(text)
    joined = " ".join(texts)
    return joined if joined.strip() else ""


def _tool_call(name: str, payload: dict) -> CodexToolCall:
    if payload["type"] == "custom_tool_call":
        text = payload.get("input")
        return CodexToolCall(name, {}, text if isinstance(text, str) else "")
    namespace = payload.get("namespace")
    prefix = f"{namespace}__" if isinstance(namespace, str) and namespace else ""
    return CodexToolCall(prefix + name, _arguments(payload.get("arguments")), "")


def _arguments(raw: object) -> dict:
    if not isinstance(raw, str):
        return {}
    try:
        parsed = json.loads(raw)
    except ValueError:
        return {}
    return parsed if isinstance(parsed, dict) else {}
