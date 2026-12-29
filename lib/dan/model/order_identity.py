from dataclasses import dataclass, fields
from typing import Self

from dan.model.policy_fault import PolicyFault


@dataclass(frozen=True)
class OrderIdentity:
    order: str
    group: str
    parent: str | None
    goal: str
    done_when: str
    attempt_of: str | None
    dependencies: tuple[str, ...]

    @classmethod
    def from_answer(cls, record: dict) -> Self:
        match {"parent": None, "attempt_of": None, "dependencies": [], **record}:
            case {"id": str(order), "group": str(group), "parent": str() | None as parent, "goal": str(goal),
                  "done_when": str(done_when), "attempt_of": str() | None as attempt_of,
                  "dependencies": [*dependencies]} if all(isinstance(item, str) for item in dependencies):
                return cls(order, group, parent, goal, done_when, attempt_of, tuple(dependencies))
        raise PolicyFault("unreadable-json")

    def differences(self, other: Self) -> tuple[str, ...]:
        return tuple(field.name for field in fields(self)
                     if getattr(self, field.name) != getattr(other, field.name))
