# codechi:test zut
import pytest


@pytest.mark.parametrize("record,expected", [
    pytest.param({"build_seconds": 160.4}, ", build 160 s", id="round-down"),
    pytest.param({"build_seconds": 0}, ", build 0 s", id="zero"),
    pytest.param({"build_seconds": 12.6}, ", build 12 s", id="floor-12.6"),
    pytest.param({"build_seconds": 59.96}, ", build 59 s", id="floor-59.96"),
    pytest.param({"build_seconds": 3.9999999999999996}, ", build 4 s", id="computed-4.0"),
    pytest.param({}, "", id="empty"),
    pytest.param(None, "", id="none"),
    pytest.param({"build_seconds": True}, "", id="true"),
    pytest.param({"build_seconds": "160"}, "", id="string-value"),
])
def test_build_part(record, expected):
    from dan.timefmt.build_seconds import build_part

    assert build_part(record) == expected
