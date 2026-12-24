import json
from pathlib import Path

from dan.testing import scheduler as loop
from dan.testing.scheduler import utc_stamp as stamp
from dan.testing.scheduler_idle_clear import NOW


def write_transcript(path: Path, ctx: int, ended: bool = False, background: bool = False,
                     idle_min: int = 51, now: float = NOW) -> None:
    last = now - idle_min * 60
    records = []
    if background:
        records.append({"type": "assistant", "timestamp": stamp(last - 1), "message": {"content": [
            {"type": "tool_use", "id": "toolu_bg", "name": "Bash", "input": {
                "command": "long task", "run_in_background": True}}]}})
    records.extend([
        {"type": "assistant", "timestamp": stamp(last), "message": {"usage": {
            "input_tokens": 10, "cache_read_input_tokens": ctx - 10, "cache_creation_input_tokens": 0}}},
        {"type": "system", "subtype": "turn_duration", "timestamp": stamp(last)},
    ])
    if ended:
        records.append({"type": "user", "timestamp": stamp(now + 1),
                        "message": {"role": "user", "content": "/start-clean a"}})
        records.append({"type": "system", "subtype": "turn_duration", "timestamp": stamp(now + 4)})
    loop.write(path, "".join(json.dumps(record) + "\n" for record in records))
