import subprocess
from types import SimpleNamespace

import pytest

import zone_tool.start_runner as runner


@pytest.mark.parametrize("launch,expected", [
    ("~/fake-launchctl", "fake-launchctl"),
    ("/x/fake-launchctl", "/x/fake-launchctl"),
])
def test_start_runner_launch_path(tmp_path, monkeypatch, launch, expected):
    calls = []

    def run(*args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_BUILDQ_LAUNCH", launch)
    monkeypatch.setattr(runner, "subprocess", SimpleNamespace(run=run))
    result = runner.start_runner(tmp_path / "queue", agents=tmp_path / "agents")
    assert len(calls) == 1
    assert calls[0][0][0] == [str(tmp_path / expected), "kickstart"]
    assert result is None
