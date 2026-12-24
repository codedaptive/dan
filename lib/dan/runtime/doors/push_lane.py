from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PushLane:
    wt: str | Path
    target: str
    lane: str
    feature: str
