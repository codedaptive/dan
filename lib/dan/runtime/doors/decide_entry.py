from dataclasses import dataclass
from datetime import datetime
from typing import Self


@dataclass(frozen=True)
class DecideEntry:
    date: str
    kind: str
    team: str
    subject: str
    text: str

    @classmethod
    def from_timestamp(cls, timestamp: float, kind: str, team: str, subject: str, text: str) -> Self:
        return cls(datetime.fromtimestamp(timestamp).date().isoformat(), kind, team, subject, text)
