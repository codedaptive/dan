from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Protocol

from dan.model.correction_input import CorrectionInput
from dan.model.correction_result import CorrectionResult
from dan.model.files import FilePath
from dan.model.policy_result import PolicyResult
from dan.model.promotion import Evaluation
from dan.model.stored_results import StoredResults


class PromotionPolicy(Protocol):
    def evaluate(self, transition: str, parent: str, revision: str, scope: str,
                 policy: Mapping, results: Sequence[Mapping], *,
                 revisions: Mapping[str, str] | None = None, order: str | None = None,
                 store: FilePath | None = None) -> Evaluation: ...

    def record_result(self, order: str, result: PolicyResult, *, store: FilePath | None = None) -> None: ...

    def stored_results(self, order: str, *, store: Path) -> StoredResults: ...

    def correction(self, input: CorrectionInput) -> CorrectionResult: ...
