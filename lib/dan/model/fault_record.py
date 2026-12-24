from dataclasses import dataclass


@dataclass(frozen=True)
class FaultRecord:
    time: float
    tool: str
    version: str
    reason: str
    folder: str
    minutes_lost: float
