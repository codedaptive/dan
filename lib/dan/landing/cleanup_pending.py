"""A closed child whose folder cleanup still waits."""
from dataclasses import dataclass


@dataclass(frozen=True)
class CleanupPending:
    id: str
    group: str
    error: str
