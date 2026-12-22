from dataclasses import dataclass


@dataclass(frozen=True)
class MilestoneStatus:
    date: str
    who: str
    text: str
