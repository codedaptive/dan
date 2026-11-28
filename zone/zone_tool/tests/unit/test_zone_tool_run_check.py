"""The process invocation used by a scoped check, and the could-not-run values it and guard_run return."""
import subprocess

import pytest

from zone_tool.check_could_not_run import CHECK_COULD_NOT_RUN
from zone_tool.could_not_run_refusal import CouldNotRunRefusal
from zone_tool.run_check import run_check


@pytest.mark.parametrize("holds", [
    pytest.param(lambda: not CHECK_COULD_NOT_RUN, id="sentinel-falsy"),
    pytest.param(lambda: CHECK_COULD_NOT_RUN is not False and CHECK_COULD_NOT_RUN is not None, id="sentinel-distinct"),
    pytest.param(lambda: isinstance(CouldNotRunRefusal("x"), str) and CouldNotRunRefusal("x") == "x",
                 id="refusal-is-its-text"),
])
def test_could_not_run_values(holds):
    assert holds()


def test_run_check_invokes_only_the_check_without_timeout(tmp_path, monkeypatch):
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return subprocess.CompletedProcess(argv, 0, str(tmp_path / ".git") if argv[0] == "git" else "", "")

    (tmp_path / ".git").mkdir()
    monkeypatch.setattr(subprocess, "run", run)
    monkeypatch.setenv("ZONE_CHECK_CMD", "printf ok")
    monkeypatch.delenv("ZONE_CHECK", raising=False)
    monkeypatch.setenv("CODETEAM_TEST_GROUP", "unit")
    run_check(tmp_path, "pk/A", "tree", {})
    assert [argv for argv, _ in calls if argv[0] != "git"] == [
        ["sh", "-c", 'printf ok "$@"', "zone-check", "pk/A"]
    ]
    assert all("clean" not in str(arg) for argv, _ in calls for arg in argv)
    assert all("timeout" not in kwargs for _, kwargs in calls)
