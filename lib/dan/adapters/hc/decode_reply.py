import json

from dan.model.errors import TerminalError


def decode_reply(line: bytes) -> dict:
    reply = json.loads(line)
    if "error" in reply:
        error = reply["error"]
        data = error["data"]
        raise TerminalError(data["kind"], error["message"], data.get("hint") or "")
    return reply["result"]
