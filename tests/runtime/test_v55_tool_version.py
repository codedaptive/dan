from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("local_exists", [
    pytest.param(True, id="found-only-in-local-bin"),
    pytest.param(False, id="missing-in-both"),
])
def test_tool_version(local_exists, tmp_path, monkeypatch, load_session_module):
    monkeypatch.setenv("HOME", str(tmp_path))
    path_dir = tmp_path / "path"
    path_dir.mkdir()
    monkeypatch.setenv("PATH", str(path_dir))
    local_bin = tmp_path / ".local" / "bin"
    if local_exists:
        local_bin.mkdir(parents=True)
        tool = local_bin / "faketool"
        tool.write_text("")
        tool.chmod(0o755)

    calls = []

    def run(cmd, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="faketool 1.2.3\n", stderr="")

    host = SimpleNamespace(shutil=shutil, Path=Path,
                           subprocess=SimpleNamespace(run=run, SubprocessError=subprocess.SubprocessError))
    module = load_session_module("manifest/tool_version", host)
    result = module.tool_version("faketool")

    if local_exists:
        assert result == f"faketool 1.2.3 ({tmp_path / '.local' / 'bin' / 'faketool'})"
        assert calls == [[str(tmp_path / ".local" / "bin" / "faketool"), "--version"]]
    else:
        assert result.startswith("missing")
        assert "PATH" in result
        assert str(tmp_path / ".local" / "bin") in result
