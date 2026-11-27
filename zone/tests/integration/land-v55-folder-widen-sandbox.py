"""Shared real-jj sandbox for folder-widen integration tests."""
import importlib
import json
import os
import subprocess
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
JJ = "/opt/homebrew/bin/jj"
cl = setup.load_entry("cl_folder_widen_real")


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    for key in list(os.environ):
        if key.startswith(("GIT_", "JJ_", "CODETEAM_", "HERDR_")):
            monkeypatch.delenv(key)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / "config"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / "gitconfig"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args):
        return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)

    git("init", "-q", "-b", "main")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@local")
    git("config", "commit.gpgSign", "false")
    for name in ("app/a.txt", "app/b.txt", "lib/l.txt", "gen/out.json", "README.md", "temperare.toml"):
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name + "\n")
    (repo / "share").mkdir()
    (repo / "share/m.py").write_text('WHERE = "repo"\n')
    (repo / "tests/unit").mkdir(parents=True)
    (repo / "tests/unit/conftest.py").write_text(
        'import sys\nfrom pathlib import Path\n'
        'sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))\n'
    )
    (repo / "tests/unit/t.py").write_text(
        'from pathlib import Path\nimport m\n\n'
        'def test_folder_import():\n'
        '    assert Path(m.__file__).resolve() == Path(__file__).resolve().parents[2] / "share" / "m.py"\n'
    )
    git("add", ".")
    git("commit", "-qm", "seed")
    git("branch", "integration")
    git("branch", "landing")
    manifest = tmp_path / "team.toml"

    def configure(roots, generated=False, orchestrator_owns=None, owns=None, lib_owns=None):
        manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                            + (f'orchestrator_owns = {json.dumps(orchestrator_owns)}\n' if orchestrator_owns else '')
                            + f'[land]\nv55 = true\nseed_index = false\nroot_files = {json.dumps(roots)}\n'
                            + ('generated = { "gen/out.json" = ["app/a.txt"] }\n' if generated else '')
                            + f'[[lanes]]\nname = "app"\npath = "app"\nowns = {json.dumps(owns or ["app"])}\ndeps = ["lib"]\n'
                            + f'[[lanes]]\nname = "lib"\npath = "lib"\nowns = {json.dumps(lib_owns or ["lib"])}\n')
        team = cl.Team(manifest)
        team.notify = lambda *args, **kwargs: None
        return team

    def cut(team, name, paths=None):
        cl.cmd_wo_cut(team, SimpleNamespace(zone="app", wo=name, paths=paths, staff_as_orc=False))

    def jj(team, folder, *args):
        env = dict(os.environ, JJ_CONFIG=str(cl.jj_config(team)))
        return subprocess.run([JJ, "--ignore-working-copy", *args], cwd=folder, env=env,
                              check=True, capture_output=True, text=True).stdout

    return SimpleNamespace(configure=configure, cut=cut, jj=jj, repo=repo)
