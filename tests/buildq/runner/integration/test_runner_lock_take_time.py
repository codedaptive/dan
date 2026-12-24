# codechi:test zit
import pytest

from dan.buildq.runner.take_runner_lock import take_runner_lock


@pytest.mark.parametrize("retake", [
    pytest.param(False, id="first-take"),
    pytest.param(True, id="retake-newer-time"),
])
def test_runner_lock_take_time(ports, tmp_path, retake):
    if retake:
        token = take_runner_lock(ports, tmp_path, False)
        assert token is not None
        ports.files.unlock(token)
        ports.clock.sleep(12)
    now = ports.clock.now()
    token = take_runner_lock(ports, tmp_path, False)
    assert token is not None
    try:
        assert ports.files.read_text(tmp_path / ".runner.lock") == repr(now) + "\n"
    finally:
        ports.files.unlock(token)
