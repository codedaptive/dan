from dataclasses import dataclass
from typing import Self, TypeVar

from dan.model.policy_fault import PolicyFault

_T = TypeVar("_T")


def _items(value: object, kind: type[_T]) -> tuple[_T, ...]:
    if not isinstance(value, list) or not all(isinstance(item, kind) for item in value):
        raise PolicyFault("unreadable-json")
    return tuple(value)


@dataclass(frozen=True)
class Evaluation:
    eligible: bool
    requirements: tuple[str, ...]
    missing: tuple[str, ...]
    failed: tuple[str, ...]
    held: tuple[str, ...]
    stale: tuple[str, ...]
    reasons: tuple[tuple[dict, ...], ...]
    state: str | None = None

    @classmethod
    def from_answer(cls, answer: object) -> Self:
        if not isinstance(answer, dict) or type(answer.get("eligible")) is not bool:
            raise PolicyFault("unreadable-json")
        entries = _items(answer.get("requirements"), dict)
        return cls(
            eligible=answer["eligible"],
            requirements=_items([entry.get("requirement") for entry in entries], str),
            missing=_items(answer.get("missing"), str),
            failed=_items(answer.get("failed"), str),
            held=_items(answer.get("held"), str),
            stale=_items(answer.get("stale"), str),
            reasons=tuple(_items(entry.get("alternatives"), dict) for entry in entries),
            state=answer.get("state"),
        )
