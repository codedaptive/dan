"""Turn states and the time allowed for a session start to appear before retry or recovery."""

from dataclasses import dataclass
from pathlib import Path

READY = ("idle", "done")
START_GRACE_S = 120


@dataclass(frozen=True)
class Mirror:
    """Branch settings captured when the program reads a team's manifest."""
    repo: Path
    m: dict
    prefix: str
    exchange: str
    integration: str
    base: str
    lab: bool
