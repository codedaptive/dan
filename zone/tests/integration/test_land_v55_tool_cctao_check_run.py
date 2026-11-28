import importlib
import os
import pwd
import subprocess
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="zone integration group only",
)

cl = setup.load_entry("cl_cctao_check")


@pytest.mark.parametrize("home_known,on_path,local_bin,expected", [
    (True, True, True, "path"),
    (True, False, True, "local"),
    (True, False, False, None),
    (False, True, True, "path"),
    (False, False, True, None),
], ids=["on_path", "local_bin_only", "neither", "no_home_on_path", "no_home_neither"])
def test_cctao_lookup(monkeypatch, tmp_path, home_known, on_path, local_bin, expected):
    home = tmp_path / "home"
    path_dir = tmp_path / "path"
    local_dir = (home if home_known else tmp_path / "~") / ".local" / "bin"
    path_dir.mkdir()
    local_dir.mkdir(parents=True)
    path_cctao, local_cctao = path_dir / "cctao", local_dir / "cctao"
    for enabled, executable in [(on_path, path_cctao), (local_bin, local_cctao)]:
        if enabled:
            executable.write_text("#!/bin/sh\n")
            executable.chmod(0o755)
    monkeypatch.setenv("PATH", str(path_dir))
    if home_known:
        monkeypatch.setenv("HOME", str(home))
    else:
        monkeypatch.chdir(tmp_path)
        monkeypatch.delenv("HOME", raising=False)
        monkeypatch.setattr(pwd, "getpwuid", Mock(side_effect=KeyError))
    result = subprocess.CompletedProcess([], 0)
    run = Mock(return_value=result)
    monkeypatch.setattr(cl.subprocess, "run", run)
    try:
        got = cl.cctao_check_run(tmp_path, [], "tools/rules.toml", "base-sha")
    except RuntimeError as exc:
        assert expected is None, f"expected {expected} cctao to run, got {exc}"
        assert str(exc) == (
            f"cctao is not on PATH nor in {home}/.local/bin" if home_known
            else "cctao is not on PATH nor in ~/.local/bin (not searched: no home known)"
        )
        run.assert_not_called()
        return
    assert expected is not None, "expected a RuntimeError when cctao is absent"
    assert got is result
    run.assert_called_once()
    assert run.call_args.args[0][0] == str({"path": path_cctao, "local": local_cctao}[expected])


def test_paths_resolve_from_current_subfolder(monkeypatch, tmp_path):
    sub = tmp_path / "sub"
    sub.mkdir()
    monkeypatch.chdir(sub)
    monkeypatch.setattr(cl.shutil, "which", lambda name: "/fake/cctao")
    result = subprocess.CompletedProcess([], 4, "report", "stderr")
    run = Mock(return_value=result)
    monkeypatch.setattr(cl.subprocess, "run", run)
    assert cl.cctao_check_run(tmp_path, ["a.py", "../b.py"], "tools/rules.toml", "base-sha") is result
    run.assert_called_once_with(["/fake/cctao", "check", "--json", "--rules", "tools/rules.toml", "--base", "base-sha", "sub/a.py", "b.py"],
                                cwd=tmp_path, capture_output=True, text=True, timeout=1800)


def test_no_paths_passes_no_extra_arguments(monkeypatch, tmp_path):
    monkeypatch.setattr(cl.shutil, "which", lambda name: "/fake/cctao")
    run = Mock(return_value=subprocess.CompletedProcess([], 1))
    monkeypatch.setattr(cl.subprocess, "run", run)
    assert cl.cctao_check_run(tmp_path, [], "tools/rules.toml", "base-sha").returncode == 1
    assert run.call_args.args[0] == ["/fake/cctao", "check", "--json", "--rules", "tools/rules.toml", "--base", "base-sha"]


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired("cctao", 1800), OSError("cannot execute")], ids=["timeout", "oserror"])
def test_execution_errors_become_runtime_errors(monkeypatch, tmp_path, error):
    monkeypatch.setattr(cl.shutil, "which", lambda name: "/fake/cctao")
    monkeypatch.setattr(cl.subprocess, "run", Mock(side_effect=error))
    with pytest.raises(RuntimeError):
        cl.cctao_check_run(tmp_path, [], "tools/rules.toml", "base-sha")

