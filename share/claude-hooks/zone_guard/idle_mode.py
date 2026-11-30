"""The team's idle mode: what the loop does with a session once it is idle after the 70% prompt.

Read from the team manifest (manifest()), its `[v2] idle_mode`. "clear" means the loop clears an idle staff
session (or ends a lane) once its /start-clean handoff is filed; anything else means compact. Unset means
compact, so a team that sets nothing keeps today's text. The loop reads the same key for its own idle handling
(set idle-exit); the hook reads it only to name the right handoff in its text.
"""
import tomllib
from pathlib import Path

from zone_guard.manifest import manifest


def idle_mode() -> str:
    """ "clear" when the manifest's [v2] idle_mode is exactly "clear"; otherwise "compact", including when the
    manifest is missing, unreadable, unparsable or not UTF-8, or [v2] is not a table."""
    try:
        data = tomllib.loads(Path(manifest()).read_text())
    except (OSError, ValueError):   # ValueError covers tomllib.TOMLDecodeError and a non-UTF-8 file
        return "compact"
    v2 = data.get("v2")
    return "clear" if isinstance(v2, dict) and v2.get("idle_mode") == "clear" else "compact"
