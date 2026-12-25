# codechi:test zut
from pathlib import Path

from dan.model.handoffs_dir import HANDOFFS_DIR


def test_handoffs_dir():
    assert HANDOFFS_DIR == Path("ledger/handoffs")
