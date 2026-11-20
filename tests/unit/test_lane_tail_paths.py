import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "share"))
from lane_tail_paths import lane_tail_paths


def test_all_path_like_tokens_are_normalized(tmp_path):
    lines = [f"FAILED {tmp_path}/tests/unit/test_x.py::test_a - assert 1", "./pk/A/ ./pk/./B.py"]
    assert lane_tail_paths(lines, tmp_path) == {
        "FAILED", "tests/unit/test_x.py", "test_a", "-", "assert", "1", "pk/A", "pk/B.py",
    }


def test_empty_lines_have_no_tokens(tmp_path):
    assert lane_tail_paths([], tmp_path) == set()
