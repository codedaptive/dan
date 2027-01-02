from dan.ports.finding_counts import FindingCounts


class CcfndLib(FindingCounts):
    def __init__(self, native: FindingCounts) -> None:
        self.native = native

    def finding_counts(self, findings: list[dict], sent_back: list[dict], receipts: bool = False, *,
                       g2: list[dict] | tuple = ()) -> dict:
        return self.native.finding_counts(findings, sent_back, receipts, g2=g2)
