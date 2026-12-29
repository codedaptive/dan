from collections.abc import Mapping, Sequence
from typing import Protocol

from dan.model.policy_result import PolicyResult
from dan.model.promotion import Evaluation


class PromotionPolicy(Protocol):
    def evaluate(self, transition: str, parent: str, revision: str, scope: str,
                 policy: Mapping, results: Sequence[Mapping], *,
                 revisions: Mapping[str, str] | None = None, order: str | None = None,
                 store: str | None = None) -> Evaluation: ...

    def record_result(self, order: str, result: PolicyResult, *, store: str | None = None,
                      revisions: Mapping[str, str] | None = None) -> None: ...
