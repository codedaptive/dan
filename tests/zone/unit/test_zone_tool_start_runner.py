# codechi:test zut
import pytest


@pytest.mark.parametrize("launch,expected", [
    ("~/fake-launchctl", "fake-launchctl"),
    ("/x/fake-launchctl", "/x/fake-launchctl"),
])
def test_start_runner_launch_path(zone_ports, tmp_path, monkeypatch, launch, expected):
    calls = []

    def run(*args, **kwargs):
        calls.append((args, kwargs))
        from dan.model.process import Result
        return Result(0)

    zone_ports.env["HOME"] = str(tmp_path)
    zone_ports.env["CODETEAM_BUILDQ_LAUNCH"] = launch
    monkeypatch.setattr(zone_ports.proc, "run", run)
    result = zone_ports.rules.start_runner(zone_ports, tmp_path / "queue", agents=tmp_path / "agents")
    assert len(calls) == 1
    assert calls[0][0][0] == [str(tmp_path / expected), "kickstart"]
    assert result is None
