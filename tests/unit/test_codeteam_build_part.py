# codechi:test rit
import pytest


@pytest.mark.parametrize("record,expected", [
    pytest.param({"build_seconds": 160.4}, ", build 160 s", id="round-down"),
    pytest.param({"build_seconds": 0}, ", build 0 s", id="zero"),
    pytest.param({"build_seconds": 12.6}, ", build 13 s", id="round-up"),
    pytest.param({}, "", id="empty"),
    pytest.param(None, "", id="none"),
    pytest.param({"build_seconds": True}, "", id="true"),
    pytest.param({"build_seconds": "160"}, "", id="string-value"),
])
def test_build_part(record, expected):
    from dan.timefmt.build_seconds import build_part

    assert build_part(record) == expected
