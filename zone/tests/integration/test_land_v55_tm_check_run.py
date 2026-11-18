import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)

loader = importlib.machinery.SourceFileLoader("cl_tm_check", str(ROOT / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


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

