"""The owner and deciding step of a lane wall refusal."""
from dataclasses import dataclass


ORCHESTRATOR = "orchestrator"


@dataclass(frozen=True)
class Refusal:
    owner: str
    step: str
