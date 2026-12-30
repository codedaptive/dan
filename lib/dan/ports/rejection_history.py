from typing import Protocol

from dan.model.correction_result import CorrectionResult
from dan.model.files import FilePath
from dan.model.order_intent import OrderIntent
from dan.model.rejection import Rejection
from dan.model.rejection_entry import RejectionEntry


class RejectionHistory(Protocol):
    def record(self, root: str, rejection: Rejection, *, intent: OrderIntent, team_root: FilePath) -> bool:
        """True if written, False if already recorded identically; a conflict raises RejectionHistoryError."""
        ...

    def history(self, root: str, *, team_root: FilePath) -> tuple[Rejection, ...]:
        """The root's rejections in recorded order."""
        ...

    def record_outcome(self, root: str, submission_id: str, result: CorrectionResult, *,
                       team_root: FilePath) -> bool:
        """Write a recorded submission's outcome once; a different one is refused."""
        ...

    def authorize(self, root: str, submission_id: str, *, by: str, at: str, team_root: FilePath) -> bool:
        """Record the designer's go-ahead once, only for a `refer` outcome."""
        ...

    def consume(self, root: str, submission_id: str, *, successor: str, team_root: FilePath) -> bool:
        """True if written, False for the same successor; another successor or an ineligible entry is refused."""
        ...

    def entry(self, root: str, submission_id: str, *, team_root: FilePath) -> RejectionEntry | None: ...

    def entry_for_order(self, order: str, *, team_root: FilePath,
                        successor: str | None = None) -> RejectionEntry:
        """The one eligible entry for the order, counting one already consumed by `successor`.
        None or several raise RejectionHistoryError."""
        ...
