from dataclasses import dataclass

from .harness import Harness


@dataclass(frozen=True)
class Selection:
    harness: Harness
    model: str
    peer: bool = False
