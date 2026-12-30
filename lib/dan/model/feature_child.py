from dataclasses import dataclass
from typing import Self

from dan.model.policy_fault import PolicyFault


@dataclass(frozen=True)
class FeatureChild:
    id: str
    group: str
    state: str
    dependencies: tuple[str, ...]
    unmet_dependencies: tuple[str, ...]
    cleanup_pending: bool
    attempt_of: str | None = None

    @classmethod
    def from_answer(cls, answer: object) -> Self:
        match answer:
            case {"id": str(child), "group": str(group), "state": str(state), "dependencies": [*dependencies],
                  "unmet_dependencies": [*unmet], "cleanup_pending": bool(cleanup_pending), **rest
                  } if (all(isinstance(item, str) for item in (*dependencies, *unmet))
                        and isinstance(rest.get("attempt_of"), str | None)):
                return cls(child, group, state, tuple(dependencies), tuple(unmet), cleanup_pending,
                           rest.get("attempt_of"))
        raise PolicyFault("unreadable-json")
