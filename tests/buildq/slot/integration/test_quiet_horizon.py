# codechi:test zit
import pytest

from dan.buildq.slot.admission import QueueUnavailable, ensure_runner, wait_in_queue
from dan.paths.env_name import env_name


@pytest.mark.parametrize("content,expected_offset,granted", [
    pytest.param("fresh", 60.0, True, id="fresh-take"),
    pytest.param("stale", -60.0, False, id="stale-take"),
    pytest.param("", None, False, id="empty-content"),
    pytest.param("garbage\n", None, False, id="unparsable-content"),
    pytest.param("inf\n", None, False, id="infinite-content"),
    pytest.param("nan\n", None, False, id="nan-content"),
])
def test_quiet_horizon(ports, world, content, expected_offset, granted):
    ports.env[env_name("CODETEAM_BUILDQ_STALE")] = "60"
    ports.env[env_name("CODETEAM_BUILDQ_TICK")] = "0.1"
    now = ports.clock.now()
    token = ports.files.lock(world.q / ".runner.lock")
    assert token is not None
    try:
        if content == "fresh":
            content = repr(now) + "\n"
        elif content == "stale":
            content = repr(now - 120.0) + "\n"
        ports.files.write_locked(token, content)
        world.put("job", state="queued")
        job_file = world.q / "job.json"
        horizon = ensure_runner(ports, world.q)
        assert horizon == (0.0 if expected_offset is None else now + expected_offset)
        if granted:
            ports.clock.call_later(1.0, lambda: world.write(job_file, {"state": "running"}))
            wait_in_queue(ports, world.q, job_file, horizon)
            assert world.read("job")["state"] == "running"
        else:
            with pytest.raises(QueueUnavailable, match="quiet"):
                wait_in_queue(ports, world.q, job_file, horizon)
            assert ports.clock.now() == now
    finally:
        ports.files.unlock(token)
