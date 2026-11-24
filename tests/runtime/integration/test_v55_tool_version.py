import os
import shutil
import subprocess
from types import SimpleNamespace

import pytest

# A stand-in for os when no home is known: expanduser returns its argument unchanged, as os.path.expanduser does.
NO_HOME_OS = SimpleNamespace(path=SimpleNamespace(expanduser=lambda p: p))


@pytest.mark.parametrize("case", [
    pytest.param("found-only-in-local-bin", id="found-only-in-local-bin"),
    pytest.param("missing-in-both", id="missing-in-both"),
    pytest.param("no-home", id="no-home"),
])
def test_tool_version(case, tmp_path, monkeypatch, load_session_module):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.chdir(tmp_path)
    path_dir = tmp_path / "path"
    path_dir.mkdir()
    monkeypatch.setenv("PATH", str(path_dir))
    local_bin = tmp_path / ".local" / "bin"
    if case == "found-only-in-local-bin":
        local_bin.mkdir(parents=True)
        tool = local_bin / "faketool"
        tool.write_text("")
        tool.chmod(0o755)

    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="faketool 1.2.3\n", stderr="")

    host = SimpleNamespace(shutil=shutil, os=NO_HOME_OS if case == "no-home" else os,
                           subprocess=SimpleNamespace(run=run, SubprocessError=subprocess.SubprocessError))
    module = load_session_module("manifest/tool_version", host)
    result = module.tool_version("faketool")

    if case == "found-only-in-local-bin":
        assert result == f"faketool 1.2.3 ({tmp_path / '.local' / 'bin' / 'faketool'})"
        assert calls == [[str(tmp_path / ".local" / "bin" / "faketool"), "--version"]]
    elif case == "missing-in-both":
        assert result.startswith("missing")
        assert "PATH" in result
        assert str(tmp_path / ".local" / "bin") in result
    else:
        assert result == "missing (not on PATH nor in ~/.local/bin)"
        assert calls == []


def test_tool_version_no_home_cwd_local_bin(tmp_path, monkeypatch, load_session_module):
    monkeypatch.delenv("HOME", raising=False)
    monkeypatch.chdir(tmp_path)
    path_dir = tmp_path / "path"
    path_dir.mkdir()
    monkeypatch.setenv("PATH", str(path_dir))
    tool = tmp_path / "~" / ".local" / "bin" / "faketool"
    tool.parent.mkdir(parents=True)
    tool.write_text("#!/bin/sh\nprintf ran > marker\nprintf 'faketool 1.2.3\\n'\n")
    tool.chmod(0o755)
    host = SimpleNamespace(shutil=shutil, os=NO_HOME_OS, subprocess=subprocess)
    module = load_session_module("manifest/tool_version", host)

    result = module.tool_version("faketool")

    assert result == "missing (not on PATH nor in ~/.local/bin)"
    assert not (tmp_path / "marker").exists()
