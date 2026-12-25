# codechi:test zut
import pytest

from dan.buildq.runner.jin_rerun import jin_rerun


@pytest.mark.parametrize("rc, repeats, repeated, step", [
    pytest.param(4, 0, False, "requeue", id="first-exit-4-requeues"),
    pytest.param(4, 2, True, "requeue", id="third-exit-4-requeues-after-repeat"),
    pytest.param(4, 3, False, "settle", id="fourth-exit-4-settles"),
    pytest.param(4, 7, True, "settle", id="past-cap-exit-4-settles-after-repeat"),
    pytest.param(5, 0, False, "repeat", id="first-exit-5-repeats"),
    pytest.param(5, 2, False, "repeat", id="exit-5-repeats-after-two-requeues"),
    pytest.param(5, 3, False, "repeat", id="exit-5-repeats-at-requeue-cap"),
    pytest.param(5, 1, True, "settle", id="second-exit-5-settles"),
    pytest.param(5, 0, True, "settle", id="repeated-exit-5-settles-regardless-of-count"),
])
def test_jin_rerun(rc, repeats, repeated, step):
    assert jin_rerun(rc, repeats, repeated) == step
