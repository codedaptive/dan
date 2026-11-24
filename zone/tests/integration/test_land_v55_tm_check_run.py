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


@pytest.mark.parametrize("on_path,local_bin,expected", [
    (True, True, "path"),
    (False, True, "local"),
    (False, False, None),
], ids=["on_path", "local_bin_only", "neither"])
def test_tm_lookup(monkeypatch, tmp_path, on_path, local_bin, expected):
    home = tmp_path / "home"
    path_dir = tmp_path / "path"
    local_dir = home / ".local" / "bin"
    path_dir.mkdir()
    local_dir.mkdir(parents=True)
    path_tm, local_tm = path_dir / "tm", local_dir / "tm"
    for enabled, executable in [(on_path, path_tm), (local_bin, local_tm)]:
        if enabled:
            executable.write_text("#!/bin/sh\n")
            executable.chmod(0o755)
    monkeypatch.setenv("PATH", str(path_dir))
    monkeypatch.setenv("HOME", str(home))
    result = subprocess.CompletedProcess([], 0)
    run = Mock(return_value=result)
    monkeypatch.setattr(cl.subprocess, "run", run)
    try:
        got = cl.tm_check_run(tmp_path, [], "tools/rules.toml", "base-sha")
    except RuntimeError as exc:
        assert expected is None, f"expected {expected} tm to run, got {exc}"
        assert str(exc).startswith("tm is not on PATH")
        assert str(local_dir) in str(exc)
        run.assert_not_called()
        return
    assert expected is not None, "expected a RuntimeError when tm is absent"
    assert got is result
    run.assert_called_once()
    assert run.call_args.args[0][0] == str({"path": path_tm, "local": local_tm}[expected])


def test_paths_resolve_from_current_subfolder(monkeypatch, tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    monkeypatch.chdir(sub)
    monkeypatch.setattr(cl.shutil, "which", lambda name: "/fake/tm")
    result = subprocess.CompletedProcess([], 4, "report", "stderr")
    run = Mock(return_value=result)
    monkeypatch.setattr(cl.subprocess, "run", run)
    assert cl.tm_check_run(tmp_path, ["a.py", "../b.py"], "tools/rules.toml", "base-sha") is result
    run.assert_called_once_with(["/fake/tm", "check", "--json", "--rules", "tools/rules.toml", "--base", "base-sha", "sub/a.py", "b.py"],
                                cwd=tmp_path, capture_output=True, text=True, timeout=1800)


def test_no_paths_passes_no_extra_arguments(monkeypatch, tmp_path):
    monkeypatch.setattr(cl.shutil, "which", lambda name: "/fake/tm")
    run = Mock(return_value=subprocess.CompletedProcess([], 1))
    monkeypatch.setattr(cl.subprocess, "run", run)
    assert cl.tm_check_run(tmp_path, [], "tools/rules.toml", "base-sha").returncode == 1
    assert run.call_args.args[0] == ["/fake/tm", "check", "--json", "--rules", "tools/rules.toml", "--base", "base-sha"]


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("tm", 1800), OSError("cannot execute")], ids=["timeout", "oserror"])
def test_execution_errors_become_runtime_errors(monkeypatch, tmp_path, error):
    monkeypatch.setattr(cl.shutil, "which", lambda name: "/fake/tm")
    monkeypatch.setattr(cl.subprocess, "run", Mock(side_effect=error))
    with pytest.raises(RuntimeError):
        cl.tm_check_run(tmp_path, [], "tools/rules.toml", "base-sha")

