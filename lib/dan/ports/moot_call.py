import json

from dan.model.errors import NetworkError
from dan.model.moot_failure import MootFailure
from dan.ports.net import Net

MOOT_URL = "http://127.0.0.1:4242"
MOOT_TIMEOUT_S = 5


def moot_call(
    net: Net, tool: str, arguments: dict, url: str | None = None, *, timeout: float = MOOT_TIMEOUT_S,
    caller: str | None = None,
) -> dict | MootFailure:
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    try:
        answer = json.loads(net.post(url or MOOT_URL, json.dumps(body).encode(), timeout=timeout, headers=headers))
    except NetworkError as exc:
        return MootFailure(str(exc) or "network error", kind=_network_kind(exc), caller=caller)
    except ValueError:
        return MootFailure("invalid JSON", caller=caller)
    shape = _reply_shape(answer)
    result = answer.get("result") if isinstance(answer, dict) else None
    if not isinstance(result, dict):
        return MootFailure("no result", kind="missing-data", caller=caller, **shape)
    if result.get("isError"):
        return MootFailure(_tool_error_text(result.get("content")), caller=caller, **shape)
    content = result.get("structuredContent")
    if isinstance(content, dict):
        return content
    return MootFailure("no structuredContent", kind="missing-data", caller=caller, **shape)


def _network_kind(exc: NetworkError) -> str:
    if exc.timeout:
        return "timeout"
    return "denied" if exc.status in (401, 403) else "error"


def _reply_shape(answer: object) -> dict:
    if not isinstance(answer, dict):
        return {}
    keys = tuple(sorted(answer))
    result = answer.get("result")
    return {
        "reply_keys": keys,
        "reply_types": tuple(type(answer[key]).__name__ for key in keys),
        "has_result": "result" in answer,
        "has_is_error": isinstance(result, dict) and "isError" in result,
        "has_structured_content": isinstance(result, dict) and "structuredContent" in result,
    }


def _tool_error_text(content: object) -> str:
    if not isinstance(content, list):
        return "tool error"
    texts = [item.get("text") for item in content if isinstance(item, dict)]
    texts = [text for text in texts if isinstance(text, str) and text]
    return "\n".join(texts) if texts else "tool error"
