from dataclasses import dataclass


@dataclass(frozen=True)
class AffectedSelection:
    tests: list[list[str]]
    unresolved: int
