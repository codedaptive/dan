from dataclasses import dataclass

from dan.model.correction_result import CorrectionResult
from dan.model.order_intent import OrderIntent
from dan.model.rejection import Rejection


@dataclass(frozen=True)
class RejectionEntry:
    root: str
    submission_id: str
    intent: OrderIntent
    rejections: tuple[Rejection, ...]
    outcome: CorrectionResult | None
    authorization: tuple[str, str] | None
    consumed_by: str | None
