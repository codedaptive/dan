import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_run_union import run_union


@pytest.mark.parametrize("rows, expected", [
    ([{"end": 600, "ran": 600}, {"end": 700, "ran": 600}], 700),
    ([{"end": 300, "ran": 300}, {"end": 600, "ran": 300}], 600),
    ([{"end": 100, "ran": 100}, {"end": 150, "ran": 100}, {"ran": 40}], 190),
    ([], 0),
    ([{"end": 400, "ran": 100}, {"end": 100, "ran": 100}, {"end": 90, "ran": 20}], 200),
], ids=["overlap", "adjacent", "old-row", "empty", "disjoint-nested"])
def test_run_union(rows, expected):
    assert run_union(rows, lambda row: row["ran"]) == expected
