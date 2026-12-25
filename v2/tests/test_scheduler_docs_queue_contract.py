# codechi:test zut
import sys
from pathlib import Path

import pytest

from dan.testing.scheduler_docs_queue import DocsQueueStandIn

UNIT = Path(__file__).resolve().parents[2] / "tests" / "unit"
sys.path.append(str(UNIT))

import test_landing_docs_landed as land_contract
from landing_cases import ROOT, TIME

ROWS = next(mark.args[1] for mark in land_contract.test_docs_landed.pytestmark
            if mark.name == "parametrize" and mark.args[0] == "steps, expected")


@pytest.mark.parametrize("steps, expected", ROWS)
def test_docs_landed_stand_in(steps, expected):
    land_contract.test_docs_landed(lambda: DocsQueueStandIn(TIME, {ROOT / "review.md": "FIX"}), steps, expected)
