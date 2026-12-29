from dataclasses import dataclass
from typing import Self

from dan.model.policy_fault import PolicyFault


@dataclass(frozen=True)
class PendingCleanup:
    id: str
    group: str
    error: str

    @classmethod
    def from_answer(cls, answer: object) -> tuple[Self, ...]:
        match answer:
            case {"pending": [*entries]}:
                return tuple(map(cls._from_entry, entries))
        raise PolicyFault("unreadable-json")

    @classmethod
    def _from_entry(cls, entry: object) -> Self:
        match entry:
            case {"id": str(child), "group": str(group), "error": str(error)}:
                return cls(child, group, error)
        raise PolicyFault("unreadable-json")
