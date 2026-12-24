# codechi:test rit
"""The initial zone path walk runs before ccjin can widen a folder for a check."""
import json
from dan.program.landing import open_landing
from dan.landing.folders.paths import zone_folder_paths
import shutil
import subprocess
import sys
import tomllib

import pytest

from dan.testing.program_tools import calls, tool_environment
from entry_team import ROOT


@pytest.mark.program
def test_sparse_zone_collects(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_MANIFEST", "")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = tmp_path / "source"
    sparse = tmp_path / "zone"
    sparse.mkdir()
    (repo / ".git").mkdir(parents=True)
    bootstrap = ("conftest.py", "pyproject.toml", "lib/dan/__init__.py", "lib/dan/testing/__init__.py")
    for name in (*bootstrap, "jin.toml"):
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, repo / name)
    (repo / "unrelated.py").touch()
    (repo / "lane").mkdir()
    (repo / "lane/test_sample.py").write_text(
        "from pathlib import Path\n"
        "def test_sample(pytestconfig):\n"
        "    plugin = pytestconfig.pluginmanager.getplugin('dan.testing')\n"
        "    assert Path(plugin.__file__) == Path.cwd() / 'lib/dan/testing/__init__.py'\n")
    tracked = [str(file.relative_to(repo)) for file in repo.rglob("*") if file.is_file()]
    (repo / ".git/paths").write_bytes(("\0".join(tracked) + "\0").encode())
    roots = tomllib.loads((ROOT / "teams/codeteam-jj.toml").read_text())["land"]["root_files"]
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\n[[lanes]]\npath = "lane"\n'
                        f'[land]\njin = 2\nroot_files = {json.dumps(roots)}\n')
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/test")
    monkeypatch.setenv("GIT_SSH_COMMAND", "")
    env = tool_environment(tmp_path)
    monkeypatch.setattr("dan.program.wujiflow.GIT", str(tmp_path / "tools/git"))
    monkeypatch.setenv("PATH", env["PATH"])
    land = open_landing(ROOT / "bin")
    team = land.team(manifest)
    paths = zone_folder_paths(land, team, "lane", at="HEAD")
    assert calls(tmp_path, "git") == [["ls-tree", "-r", "--name-only", "-z", "HEAD"]]
    for name in tracked:
        if any((repo / name).is_relative_to(repo / prefix) for prefix in paths):
            (sparse / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(repo / name, sparse / name)
    assert not (sparse / "unrelated.py").exists()
    for name in bootstrap:
        assert (sparse / name).read_bytes() == (ROOT / name).read_bytes()
    result = subprocess.run([sys.executable, "-I", "-B", "-m", "pytest", "-v", "-p", "no:cacheprovider",
                             "--basetemp", str(tmp_path / "nested"), "lane"],
                            cwd=sparse, text=True, capture_output=True, timeout=30,
                            env={**env, "HOME": str(tmp_path), "CODETEAM_MANIFEST": "",
                                 "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"})
    assert result.returncode == 0, result.stdout + result.stderr
    assert "lane/test_sample.py::test_sample PASSED" in result.stdout
