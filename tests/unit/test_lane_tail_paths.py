import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
from lane_tail_paths import lane_tail_paths


@pytest.mark.parametrize("lines, expected", [
    (["FAILED {root}/tests/unit/test_x.py::test_a - assert 1", "./pk/A/ ./pk/./B.py"],
     {"FAILED", "tests/unit/test_x.py", "test_a", "-", "assert", "1", "pk/A", "pk/B.py"}),
    ([], set()),
], ids=["normalized", "empty"])
def test_lane_tail_paths(tmp_path, lines, expected):
    assert lane_tail_paths([line.format(root=tmp_path) for line in lines], tmp_path) == expected
