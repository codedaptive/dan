from dataclasses import dataclass
from typing import Self

from dan.model.feature_child import FeatureChild
from dan.model.policy_fault import PolicyFault


@dataclass(frozen=True)
class Feature:
    parent: str
    children: tuple[FeatureChild, ...]
    parent_ready: bool

    @classmethod
    def from_answer(cls, answer: object) -> Self:
        match answer:
            case {"parent": str(parent), "children": [*children], "parent_ready": bool(parent_ready)}:
                return cls(parent, tuple(map(FeatureChild.from_answer, children)), parent_ready)
        raise PolicyFault("unreadable-json")

    def current_attempt(self, child: str) -> str:
        if all(item.id != child for item in self.children):
            raise PolicyFault("not-found")
        successors: dict[str, str] = {}
        for item in self.children:
            if item.attempt_of is None:
                continue
            if item.attempt_of in successors:
                raise PolicyFault("unreadable-json")
            successors[item.attempt_of] = item.id
        seen = {child}
        while child in successors:
            child = successors[child]
            if child in seen:
                raise PolicyFault("unreadable-json")
            seen.add(child)
        return child
