from dataclasses import dataclass
from typing import Self

from dan.model.policy_fault import PolicyFault


@dataclass(frozen=True)
class CorrectionResult:
    number: int
    successor: str
    disposition: str
    replay: bool

    @classmethod
    def from_answer(cls, answer: object) -> Self:
        match answer:
            case {"number": number, "successor": str(successor), "disposition": "issue" | "refer" as disposition,
                  "replay": bool(replay)} if type(number) is int:
                return cls(number, successor, disposition, replay)
        raise PolicyFault("unreadable-json")
