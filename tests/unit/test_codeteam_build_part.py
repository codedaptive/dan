import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))


@pytest.mark.parametrize("record,expected", [
    pytest.param({"build_seconds": 160.4}, ", build 160 s", id="round-down"),
    pytest.param({"build_seconds": 0}, ", build 0 s", id="zero"),
    pytest.param({"build_seconds": 12.6}, ", build 13 s", id="round-up"),
    pytest.param({}, "", id="empty"),
    pytest.param(None, "", id="none"),
    pytest.param("not a dict", "", id="string"),
    pytest.param([], "", id="list"),
    pytest.param({"other": 3}, "", id="other-key"),
    pytest.param({"build_seconds": True}, "", id="true"),
    pytest.param({"build_seconds": False}, "", id="false"),
    pytest.param({"build_seconds": "160"}, "", id="string-value"),
    pytest.param({"build_seconds": None}, "", id="none-value"),
])
def test_build_part(record, expected):
    from codeteam_build_part import build_part

    assert build_part(record) == expected
