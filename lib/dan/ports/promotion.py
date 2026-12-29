from collections.abc import Mapping, Sequence
from typing import Protocol

from dan.model.files import FilePath
from dan.model.policy_result import PolicyResult
from dan.model.promotion import Evaluation


class PromotionPolicy(Protocol):
    def evaluate(self, transition: str, parent: str, revision: str, scope: str,
                 policy: Mapping, results: Sequence[Mapping], *,
                 revisions: Mapping[str, str] | None = None, order: str | None = None,
                 store: FilePath | None = None) -> Evaluation: ...

    def record_result(self, order: str, result: PolicyResult, *, store: FilePath | None = None) -> None: ...
