from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class RetireOutcome:
    state: Literal["settled", "still active", "unknown"]
    fact_id: str
    reason: str
