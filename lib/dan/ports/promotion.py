from collections.abc import Mapping, Sequence
from typing import Protocol

from dan.model.promotion import Evaluation


class PromotionPolicy(Protocol):
    def evaluate(self, transition: str, parent: str, revision: str, scope: str,
                 policy: Mapping, results: Sequence[Mapping], *,
                 revisions: Mapping[str, str] | None = None) -> Evaluation: ...
