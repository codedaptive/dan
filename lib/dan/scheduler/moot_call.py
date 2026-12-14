"""One tools/call to moot over HTTP JSON-RPC, answering the tool's structuredContent or None."""
import json

from dan.model.errors import NetworkError
from dan.ports.net import Net

# The moot plugin's .mcp.json serves moot as type http: stateless JSON-RPC, one POST per call, no session header.
MOOT_URL = "http://127.0.0.1:4242"
# The scheduler's tick waits on this call, so a moot that does not answer holds it up for about this long (the
# timeout covers each socket wait, not the whole call).
MOOT_TIMEOUT_S = 5


def moot_call(net: Net, tool: str, arguments: dict, url: str | None = None) -> dict | None:
    """Call moot's `tool` with `arguments`; its structuredContent, or None on a connection, timeout,
    HTTP protocol, JSON or tool error. Never raises."""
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
