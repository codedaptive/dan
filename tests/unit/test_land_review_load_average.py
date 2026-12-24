# codechi:test zut
"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""

from types import SimpleNamespace
from unittest.mock import patch

import dan.landing.validation.reruns as subject
import pytest
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_ports  # noqa: F401


def test_local_one_minute_average(ports):
    with patch.object(ports, "local_load", return_value=1.23):
        assert subject.load_average(ports, {"local": True}) == 1.23


@pytest.mark.parametrize(
    "tier_extra, command, stdout, expected",
    [
        pytest.param({}, "sysctl -n vm.loadavg", "{ 1.23 1.10 1.00 }", 1.23, id="mac"),
        pytest.param({"shell": "wsl"}, "cat /proc/loadavg", "0.52 0.58 0.59 1/389 12345\n", 0.52, id="wsl"),
    ],
)
def test_remote_one_minute_average(ports, tier_extra, command, stdout, expected):
    tier = {"host": "fake", **tier_extra}
    with patch.object(ports, "ssh", return_value=SimpleNamespace(returncode=0, stdout=stdout)) as ssh:
        assert subject.load_average(ports, tier) == expected
    ssh.assert_called_once_with(tier, command, timeout=60)


def test_unavailable_average_is_none(ports):
    with patch.object(ports, "local_load", side_effect=OSError("unavailable")):
        assert subject.load_average(ports, {"local": True}) is None
    with patch.object(ports, "ssh", return_value=SimpleNamespace(returncode=1, stdout="")):
        assert subject.load_average(ports, {"host": "fake"}) is None


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, subject, 'check_at', 'now', 'ssh', 'tier_host', 'validation_rows', 'validation_zone')
