from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class MirrorJob:
    repo: str
    remote: str
    refs: tuple[str, ...]
    v1: str
    manifest: str
    child_s: float
    budget_s: float
    record: str
    fault_log: str | Path
    folder: str
