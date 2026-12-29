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
