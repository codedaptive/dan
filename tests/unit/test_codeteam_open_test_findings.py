import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_open_test_findings import open_test_findings


@pytest.mark.parametrize("findings, expected, use_iterator", [
    ([{"id": "a#1", "state": "open", "test": "tests A (a)", "by": "recheck"},
      {"id": "a#2", "state": "closed", "test": "tests A (a)", "by": "recheck"},
      {"id": "a#3", "state": "open", "by": "kong"},
      {"id": "a#4", "state": "open", "test": "tests B (b)", "by": "validation"},
      {"id": "a#5", "state": "open", "test": "tests C (c)"}], ["a#1", "a#5"], True),
    ([], [], False),
], ids=["open-test-non-validation", "empty"])
def test_open_test_findings(findings, expected, use_iterator):
    result = open_test_findings(iter(findings) if use_iterator else findings)
    assert ([fix["id"] for fix in result] if use_iterator else result) == expected
