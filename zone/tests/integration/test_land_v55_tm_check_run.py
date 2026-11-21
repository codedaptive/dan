import importlib
import os
import subprocess
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)

cl = setup.load_entry("cl_tm_check")


def test_missing_tm_never_runs(monkeypatch, tmp_path):
    monkeypatch.setattr(cl.shutil, "which", lambda name: None)
    run = Mock()
    monkeypatch.setattr(cl.subprocess, "run", run)
    with pytest.raises(RuntimeError, match="(?i)tm.*path"):
        cl.tm_check_run(tmp_path, [])
    run.assert_not_called()


def test_paths_resolve_from_current_subfolder(monkeypatch, tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    monkeypatch.chdir(sub)
    monkeypatch.setattr(cl.shutil, "which", lambda name: "/fake/tm")
    result = subprocess.CompletedProcess([], 4, "report", "stderr")
    run = Mock(return_value=result)
    monkeypatch.setattr(cl.subprocess, "run", run)
    assert cl.tm_check_run(tmp_path, ["a.py", "../b.py"]) is result
    run.assert_called_once_with(["/fake/tm", "check", "--json", "--rules", "temperare.toml", "sub/a.py", "b.py"],
                                cwd=tmp_path, capture_output=True, text=True, timeout=1800)


def test_no_paths_passes_no_extra_arguments(monkeypatch, tmp_path):
    monkeypatch.setattr(cl.shutil, "which", lambda name: "/fake/tm")
    run = Mock(return_value=subprocess.CompletedProcess([], 1))
    monkeypatch.setattr(cl.subprocess, "run", run)
    assert cl.tm_check_run(tmp_path, []).returncode == 1
    assert run.call_args.args[0] == ["/fake/tm", "check", "--json", "--rules", "temperare.toml"]


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("tm", 1800), OSError("cannot execute")], ids=["timeout", "oserror"])
def test_execution_errors_become_runtime_errors(monkeypatch, tmp_path, error):
    monkeypatch.setattr(cl.shutil, "which", lambda name: "/fake/tm")
    monkeypatch.setattr(cl.subprocess, "run", Mock(side_effect=error))
    with pytest.raises(RuntimeError):
        cl.tm_check_run(tmp_path, [])

