from dataclasses import dataclass

from .harness import Harness


@dataclass(frozen=True)
class BrokenRule:
    rule: str
    harness: Harness | None
    model: str | None
    reason: str
