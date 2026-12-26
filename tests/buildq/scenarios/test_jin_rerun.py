# codechi:test zut
import pytest

from dan.buildq.runner.jin_rerun import jin_rerun


@pytest.mark.parametrize("rc, repeated, step", [
    pytest.param(4, False, "broken", id="exit-4-broken"),
    pytest.param(4, True, "broken", id="repeated-exit-4-broken"),
    pytest.param(5, False, "repeat", id="first-exit-5-repeats"),
    pytest.param(5, True, "settle", id="second-exit-5-settles"),
])
def test_jin_rerun(rc, repeated, step):
    assert jin_rerun(rc, repeated) == step
