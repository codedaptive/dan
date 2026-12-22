from dataclasses import dataclass


@dataclass(frozen=True)
class Handoff:
    seat: str
    date: str
    text: str
