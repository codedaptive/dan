"""One tools/call to moot through dan.adapters.moot, answering the tool's structuredContent or None."""

from dan.adapters.moot.call_body import call_body
from dan.adapters.moot.moot_error import MootError
from dan.adapters.moot.moot_headers import MOOT_HEADERS
from dan.adapters.moot.moot_url import MOOT_URL
from dan.adapters.moot.read_answer import read_answer
from dan.model.errors import NetworkError
from dan.ports.net import Net

MOOT_TIMEOUT_S = 5


def moot_call(net: Net, tool: str, arguments: dict, url: str | None = None) -> dict | None:
    """Call moot's `tool` with `arguments`; its structuredContent, or None on a connection, timeout,
    HTTP protocol, JSON or tool error. Never raises."""
    try:
        return read_answer(net.post(
            url or MOOT_URL, call_body(tool, arguments), timeout=MOOT_TIMEOUT_S, headers=MOOT_HEADERS,
        ))
    except (NetworkError, MootError):
        return None
