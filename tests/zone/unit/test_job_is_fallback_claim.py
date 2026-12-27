# codechi:test zut
import pytest
from dan.paths.env_name import env_name
from dan.zone.job_claim_marker import job_claim_marker
from dan.zone.run_stopped import run_stopped


@pytest.mark.parametrize("job,marker,expected", [
    pytest.param(None, False, False, id="no-job"),
    pytest.param({"state": "running", "fallback": True}, False, True, id="running-fallback"),
    pytest.param({"state": "running"}, True, False, id="running-runner-marker"),
    pytest.param({"state": "queued"}, True, True, id="queued-marker"),
    pytest.param({"state": "broken", "stopped": 1}, True, True, id="cancelled-marker"),
    pytest.param({"state": "queued"}, False, False, id="queued-no-marker"),
    pytest.param({"state": "running", "fallback": True}, True, True, id="running-fallback-marker"),
])
def test_job_is_fallback_claim(zone_ports, job, marker, expected):
    from dan.zone.job_is_fallback_claim import job_is_fallback_claim

    p = zone_ports
    if job is not None:
        job = {"ticket": "T", **job}
    if marker:
        p.files.ensure_folder(p.queue)
        p.files.write(job_claim_marker(p.queue, "T"), "claim")
    assert job_is_fallback_claim(p.queue, job, ports=p) is expected


@pytest.mark.parametrize("state,fallback,marker,watch", [
    pytest.param(None, False, False, False, id="no-ticket"),
    pytest.param("running", False, True, False, id="running-runner-marker"),
    pytest.param("running", True, False, True, id="running-fallback"),
    pytest.param("queued", False, True, True, id="queued-marker"),
    pytest.param("broken", False, True, True, id="cancelled-marker"),
])
def test_run_stopped(zone_ports, state, fallback, marker, watch):
    p = zone_ports
    if state:
        p.env[env_name("CODETEAM_BUILDQ_TICKET")] = "T"
        p.files.ensure_folder(p.queue)
        job = {"ticket": "T", "state": state, "kind": "run", "class": "dev", "submitted": 1,
               "key": "k", "command": [], "worktree": "/scratch", "test_flags": [], "record": None}
        if fallback:
            job["fallback"] = True
        if state == "broken":
            job["stopped"] = 1
        p.rules.store_job(p, p.queue, "T", job)
        if marker:
            p.files.write(job_claim_marker(p.queue, "T"), "claim")
    stopped = run_stopped(p)
    if not watch:
        assert stopped is None
    else:
        assert callable(stopped)
        if state != "broken":
            assert stopped() is False
            job["stopped"] = 42
            p.rules.store_job(p, p.queue, "T", job)
        assert stopped() is True
