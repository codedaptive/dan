from dataclasses import dataclass

from .harness import Harness


@dataclass(frozen=True)
class Setting:
    source: str
    harness: Harness | None = None
    model: str | None = None
