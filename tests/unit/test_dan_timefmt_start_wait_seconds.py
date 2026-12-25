# codechi:test zut
import pytest

from dan.timefmt.start_wait_seconds import start_wait_seconds


@pytest.mark.parametrize("env,expected", [
    ({}, 10.0),
    ({"CODETEAM_BUILDQ_START_WAIT": "25"}, 25.0),
    ({"CODETEAM_BUILDQ_START_WAIT": "2.5"}, 2.5),
])
def test_start_wait_seconds(env, expected):
    assert start_wait_seconds(env) == expected


def test_start_wait_seconds_not_a_number():
    with pytest.raises(ValueError):
        start_wait_seconds({"CODETEAM_BUILDQ_START_WAIT": "x"})
