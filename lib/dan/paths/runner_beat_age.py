import json
import math
from pathlib import Path


def runner_beat_age(q: Path, *, ports) -> float | None:
    try:
        state = json.loads(ports.files.read_text(q.parent / "queue-runner.json"))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(state, dict):
        return None
    beat = state.get("beat")
    if type(beat) not in (int, float):
        return None
    try:
        beat = float(beat)
    except OverflowError:
        return None
    return ports.clock.now() - beat if math.isfinite(beat) else None
