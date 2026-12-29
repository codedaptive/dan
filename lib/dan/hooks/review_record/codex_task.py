import json
import re

_NAME = re.compile(r"(counted|join|resume)__(_?[a-z0-9]+(?:_[a-z0-9]+)*_?)(?:__[0-9]+)?")


def codex_task(first_line: str) -> tuple[str, str]:
    """The unit and review kind named by a Codex transcript's session_meta line."""
    try:
        record = json.loads(first_line)
    except ValueError:
        return "", "counted"
    payload = record.get("payload") if isinstance(record, dict) and record.get("type") == "session_meta" else None
    path = payload.get("agent_path") if isinstance(payload, dict) else None
    name = _NAME.fullmatch(path.rsplit("/", 1)[-1]) if isinstance(path, str) else None
    return (name.group(2), name.group(1)) if name else ("", "counted")
