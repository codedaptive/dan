# codechi:test zit
import pytest
from test_buildq_prove import queued  # noqa: F401


@pytest.mark.parametrize("failure", ["index_unavailable", "jin_error"])
def test_start_prove_failure(queued, world, runner, ports, monkeypatch, failure):
    from dan.model.errors import JinError
    from dan.model.jin_index_unavailable import JinIndexUnavailable

    error = (JinIndexUnavailable if failure == "index_unavailable" else JinError)("index unavailable")
    start_prove = ports.jin.start_prove

    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(ports.jin, "start_prove", fail)
    if failure == "jin_error":
        with pytest.raises(JinError) as raised:
            runner.start(queued)
        assert raised.value is error
        job = world.read("T")
        assert job["state"] == "queued" and job["started"] is None and job["pid"] is None
        return

    runner.start(queued)
    job = world.read("T")
    assert job["state"] == "broken" and job["result"] is None
    assert job["reason"] == "could not start: index unavailable"
    assert job["operation_id"]
    monkeypatch.setattr(ports.jin, "start_prove", start_prove)
    resubmitted = world.put("T", env=queued["env"], worktree=queued["worktree"], command=queued["command"])
    runner.start(resubmitted)
    restarted = world.read("T")
    assert restarted["ticket"] == "T" and restarted["state"] == "running"
    assert restarted["operation_id"] and restarted["operation_id"] != job["operation_id"]
