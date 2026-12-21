# codechi:test zut
import pytest

from dan.buildq.runner.jin_rerun import jin_rerun


@pytest.mark.parametrize("rc, repeats, step", [
    pytest.param(4, 0, "requeue", id="first-exit-4-requeues"),
    pytest.param(4, 2, "requeue", id="third-exit-4-requeues"),
    pytest.param(4, 3, "settle", id="fourth-exit-4-settles"),
    pytest.param(4, 7, "settle", id="past-cap-exit-4-settles"),
    pytest.param(5, 0, "repeat", id="first-exit-5-repeats"),
    pytest.param(5, 2, "repeat", id="third-exit-5-repeats"),
    pytest.param(5, 3, "settle", id="fourth-exit-5-settles"),
])
def test_jin_rerun(rc, repeats, step):
    assert jin_rerun(rc, repeats) == step
