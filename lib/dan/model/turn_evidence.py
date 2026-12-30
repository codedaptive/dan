from dataclasses import dataclass
from datetime import datetime
from typing import Literal


@dataclass(frozen=True)
class TurnEvidence:
    status: Literal["completed", "aborted", "none"]
    turn_started_at: datetime | None
    api_error: bool = False
