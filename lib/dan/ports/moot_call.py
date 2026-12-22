"""Call a MOOT tool over HTTP JSON-RPC."""
import json

from dan.model.errors import NetworkError
from dan.ports.net import Net

MOOT_URL = "http://127.0.0.1:4242"
MOOT_TIMEOUT_S = 5


def moot_call(net: Net, tool: str, arguments: dict, url: str | None = None) -> dict | None:
    """Return the tool's structuredContent or None on a network, JSON or tool error."""
    body = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": tool, "arguments": arguments}}
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    try:
        answer = json.loads(net.post(url or MOOT_URL, json.dumps(body).encode(), timeout=MOOT_TIMEOUT_S, headers=headers))
    except (NetworkError, ValueError):
        return None
    result = answer.get("result") if isinstance(answer, dict) else None
    if not isinstance(result, dict) or result.get("isError"):
        return None
    content = result.get("structuredContent")
    return content if isinstance(content, dict) else None
