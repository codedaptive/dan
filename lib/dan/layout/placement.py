from dataclasses import dataclass


@dataclass(frozen=True)
class Placement:
    inside: bool
    rule: str | None
    root: str | None
    allowed: dict[str, tuple[str, ...]]
    output: bool
