from dataclasses import dataclass


@dataclass(frozen=True)
class DirtyFolder:
    folder: str
    why: str
    command: str
