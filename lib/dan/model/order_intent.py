from dataclasses import dataclass


@dataclass(frozen=True)
class OrderIntent:
    goal: str
    part: str
    parent: str | None
    dependencies: tuple[str, ...]
