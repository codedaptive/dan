from typing import Protocol


class FindingCounts(Protocol):
    def finding_counts(self, findings: list[dict], sent_back: list[dict], receipts: bool = False, *,
                       g2: list[dict] | tuple = ()) -> dict: ...
