# codechi:test zit
"""A dev job returns the runner's status. A timeout leaves the ticket queued."""
import pytest
from dan.zone.cmd_job_submit import cmd_job_submit


@pytest.mark.parametrize("command,wait,expected", [("true", "0", 0), ("false", "0", 1), ("true", "1", 4)])
def test_job_outcome(runner, command, wait, expected):
    if expected != 4:
        runner.p.clock.call_later(.1, runner.tick)
    result = runner.repo.run(cmd_job_submit, "--class", "dev", "--wait", wait, "--", command)
    assert result.returncode == expected
    job, = runner.jobs().values()
    assert job["class"] == "dev"
    if expected == 4:
        assert job["state"] == "queued" and job["ticket"] in result.stdout
    else:
        assert job["state"] == "done" and job["exit"] == expected
        assert ("FAIL" if expected else "PASS") in result.stdout
