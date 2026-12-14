"""Queue selection for land, buildq and zone commands."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path


def queue_path(env: Mapping[str, str], expand: Callable[[str], str | Path], checkout: Callable[[], Path]) -> Path:
    """Read the current override, falling back to this command's checkout."""
    configured = env.get("CODETEAM_QUEUE_DIR")
    return Path(expand(configured)) if configured else checkout() / "run/queue"
