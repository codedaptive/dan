import subprocess
from types import SimpleNamespace

import pytest

import codeteam_disk_free
from codeteam_disk_free import disk_free_gib


@pytest.fixture
def fake_run(monkeypatch):
    """Installs a fake subprocess.run that answers (returncode, stdout) or raises error; the installer returns the argv list."""
    calls = []

    def install(returncode, stdout, error=None):
        def run(argv, *args, **kwargs):
            calls.append(argv)
            if error is not None:
                raise error
            return SimpleNamespace(returncode=returncode, stdout=stdout)

        monkeypatch.setattr(codeteam_disk_free.subprocess, "run", run)
        return calls

    return install


@pytest.mark.parametrize(
    ("returncode", "stdout", "error", "expected"),
    [
        pytest.param(0, "5368709120\n", None, 5.0, id="five-gib"),
        pytest.param(0, "1610612736\n", None, 1.5, id="fractional-gib"),
        pytest.param(1, "5368709120\n", None, None, id="nonzero-exit"),
        pytest.param(0, "Error: nope\n", None, None, id="garbage"),
        pytest.param(0, "", None, None, id="empty"),
        pytest.param(None, None, FileNotFoundError(), None, id="missing"),
        pytest.param(
            None, None, subprocess.TimeoutExpired("osascript", 1), None, id="timeout"
        ),
    ],
)
def test_disk_free_gib(fake_run, returncode, stdout, error, expected):
    fake_run(returncode, stdout, error)
    result = disk_free_gib("/tmp")
    assert result == expected
    if expected is not None:
        assert isinstance(result, float)


def test_disk_free_gib_passes_hostile_path_as_argument(fake_run):
    path = "/tmp/a'b\"c);$.exit(1)//x"
    calls = fake_run(0, "5368709120\n")
    assert disk_free_gib(path) == 5.0
    assert len(calls) == 1
    argv = calls[0]
    assert argv[0] == "osascript" or argv[0].endswith("/osascript")
    assert any(a == "-l" and b == "JavaScript" for a, b in zip(argv, argv[1:]))
    assert path in argv
    scripts = [arg for arg in argv if "NSURLVolumeAvailableCapacityForImportantUsageKey" in arg]
    assert scripts
    assert all(path not in script for script in scripts)
