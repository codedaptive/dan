from dataclasses import dataclass


@dataclass(frozen=True)
class DirtyFolder:
    folder: str
    why: str
    command: str
    zone: str | None = None
    request: str | None = None
    state: str = "unjoined"
    step: str | None = None
    reason: str | None = None
