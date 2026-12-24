# codechi:test zut
import pytest
from dan.model.process import Result
from dan.zone.job_process_gone import job_process_gone


@pytest.mark.parametrize("age,fallback,expected", [
    pytest.param(5, False, True, id="run-reused-pid"),
    pytest.param(0, False, False, id="run-live-pid"),
    pytest.param(5, True, False, id="fallback-live-pid"),
])
def test_job_process_gone(zone_ports, age, fallback, expected):
    zone_ports.proc.programs["job"] = lambda call: (60, Result(0))
    pid = zone_ports.proc.spawn_detached(["job"])
    job = {"state": "running", "pid": pid, "started": zone_ports.clock.now() - age, "fallback": fallback}
    assert job_process_gone(job, ports=zone_ports) is expected
