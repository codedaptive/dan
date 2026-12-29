from dataclasses import dataclass
from typing import Literal, Self

from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult


@dataclass(frozen=True)
class StoredResults:
    state: Literal["results", "empty", "absent-order", "missing-store", "malformed"]
    results: tuple[PolicyResult, ...] = ()
    detail: str = ""

    @classmethod
    def from_record(cls, record: dict) -> Self:
        match record:
            case {"results": [*entries]}:
                results = tuple(map(PolicyResult.from_json, entries))
                return cls("results" if results else "empty", results)
        raise PolicyFault("unreadable-json")
