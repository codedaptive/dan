"""The initial zone path walk runs before ccjin can widen a folder for a check."""
import json
from dan.program.landing import open_landing
from dan.landing.folders.paths import zone_folder_paths
import shutil
import subprocess
import sys
import tomllib

import pytest

from entry_team import ROOT


@pytest.mark.program
def test_sparse_zone_collects(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_MANIFEST", "")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = tmp_path / "source"
    sparse = tmp_path / "zone"
    sparse.mkdir()
    subprocess.run(["git", "init", "-q", repo], check=True)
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
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    tree = subprocess.check_output(["git", "write-tree"], cwd=repo, text=True).strip()

    roots = tomllib.loads((ROOT / "teams/codeteam-jj.toml").read_text())["land"]["root_files"]
    manifest = tmp_path / "sample.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path}"\n[[lanes]]\npath = "lane"\n'
                        f'[land]\nroot_files = {json.dumps(roots)}\n')
    monkeypatch.setenv("SSH_AUTH_SOCK", "/tmp/test")
    monkeypatch.setenv("GIT_SSH_COMMAND", "")
    monkeypatch.setenv("PATH", str(ROOT / "bin") + ":/usr/bin:/bin")
    land = open_landing(ROOT / "bin")
    team = land.team(manifest)
    paths = zone_folder_paths(land, team, "lane", at=tree)
    subprocess.run(["git", f"--work-tree={sparse}", "restore", f"--source={tree}", "--", *paths],
                   cwd=repo, check=True)
    assert not (sparse / "unrelated.py").exists()
    for name in bootstrap:
        assert (sparse / name).read_bytes() == (ROOT / name).read_bytes()
    result = subprocess.run([sys.executable, "-I", "-c",
                             "import pytest; raise SystemExit(pytest.main(['-v', 'lane']))"],
                            cwd=sparse, text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "lane/test_sample.py::test_sample PASSED" in result.stdout
