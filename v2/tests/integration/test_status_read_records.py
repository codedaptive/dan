import os
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from status_counts.read_records import read_records

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def test_integration_read_records_skips_bad_and_non_object_lines_in_order(tmp_path):
    path = tmp_path / "session.jsonl"
    path.write_text('{"n":1}\nnot-json\n[1,2]\nnull\n{"n":2}\n')
    assert list(read_records(path)) == [{"n": 1}, {"n": 2}]
