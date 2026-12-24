# codechi:test zut
"""What the submit command receives from make, including spaces in keys."""
import pytest
from dan.paths.env_name import env_name
from dan.zone.parse_submit import parse_submit


@pytest.mark.parametrize("job_class", ["dev", "post", "full"])
@pytest.mark.parametrize("key,expected", [
    ("one pkg  ", "one pkg"),
    ("one pkg owns=   pytest=-k   foo", "one pkg owns= pytest=-k foo"),
    ("one . owns=bin:zone test-group=integration", "one . owns=bin:zone test-group=integration"),
    (f"one pkg   env:{env_name('CODETEAM_KINDS_BY_NAME')}=1 env:{env_name('CODETEAM_RIT_SELECTOR')}=rit_ ",
     f"one pkg env:{env_name('CODETEAM_KINDS_BY_NAME')}=1 env:{env_name('CODETEAM_RIT_SELECTOR')}=rit_"),
    ("one pkg cmd=c423f3e16ca5", "one pkg cmd=c423f3e16ca5"),
])
def test_submit_keeps_key_scope_and_command(zone_ports, job_class, key, expected):
    command = ["make", "--no-print-directory", "test-one", "DIR=pkg", "PYTEST_ARGS=-k foo"]
    args = ["--class", job_class, "--key", key, "--scope", "pkg", "--salt", "env:X=1", "--", *command]
    job = parse_submit(args, ports=zone_ports)
    assert (job["class"], job["key"], job["scope"], job["salt"]) == (job_class, expected, "pkg", "env:X=1")
    assert job["cmd"] == command
