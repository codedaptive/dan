# codechi:test zit
"""Shell limits, explicit seconds and the default job wait."""
import pytest
from dan.zone import cmd_job_wait
from dan.zone.wait_seconds import wait_seconds


@pytest.mark.parametrize("limit, text, expected", [
    (None, "auto", 100), ("1800000", "auto", 1740), ("200000", "auto", 140),
    ("60000", "auto", 30), ("soon", "auto", 100), (None, "5", 5),
])
def test_wait_seconds(zone_ports, limit, text, expected):
    zone_ports.env = {} if limit is None else {"BASH_DEFAULT_TIMEOUT_MS": limit}
    assert wait_seconds(text, ports=zone_ports) == expected


@pytest.mark.parametrize("limit, args, expected", [
    ("1800000", [], 1740), (None, [], 100), ("1800000", ["--max", "120"], 120),
])
def test_job_wait(zone_ports, monkeypatch, limit, args, expected):
    zone_ports.env = {} if limit is None else {"BASH_DEFAULT_TIMEOUT_MS": limit}
    seen = []

    def wait(queue, ticket, seconds, *, ports):
        seen.append(seconds)
        return 0, None

    monkeypatch.setattr(cmd_job_wait, "wait_job", wait)
    assert cmd_job_wait.cmd_job_wait(["20261105-000000-abcdef", *args], ports=zone_ports) == 0
    assert seen == [expected]
