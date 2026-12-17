# codechi:test zut
import pytest
from dan.buildq.slot.silence_limit import silence_limit


@pytest.mark.parametrize(
    "env, expected",
    [
        pytest.param({}, 1200.0, id="default"),
        pytest.param({"CODETEAM_XCODEBUILD_SILENCE": "2"}, 2.0, id="setting"),
    ],
)
def test_silence_limit(env, expected):
    assert silence_limit(env) == expected
