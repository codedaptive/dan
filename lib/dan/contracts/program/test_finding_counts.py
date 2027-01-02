import pytest

from dan.adapters.ccfnd_lib import CcfndLib


class Native:
    def __init__(self, answer):
        self.answer, self.calls = answer, []

    def finding_counts(self, findings, sent_back, receipts=False, *, g2=()):
        self.calls.append((findings, sent_back, receipts, g2))
        return self.answer


@pytest.fixture
def native():
    return Native({"total": 7, "kind": {"bug": 4}})


@pytest.fixture
def finding_counts(native):
    return CcfndLib(native).finding_counts
