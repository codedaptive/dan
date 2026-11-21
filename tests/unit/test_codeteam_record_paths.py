import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_record_paths import record_paths


@pytest.mark.parametrize("text, expected", [
    ("zone-test: PASS (exit 0); record /p/.test-record-a.json\n"
     "zone-test: FAIL (exit 1); record /p/.test-record-b.json\n"
     "zone-test: HUNG (exit 124); record /p/.test-record-c.json\n"
     "zone-test: BROKEN (exit 3); record /p/.test-record-d.json\n"
     "zone-test: PASS (exit 0); record /p/.test-record-a.json\n",
     ["/p/.test-record-a.json", "/p/.test-record-b.json", "/p/.test-record-c.json", "/p/.test-record-d.json"]),
    ("log: record /p/.test-record-a.json\nall passed\n", []),
], ids=["ordered-deduplicated", "not-summary"])
def test_record_paths(text, expected):
    assert record_paths(text) == expected
