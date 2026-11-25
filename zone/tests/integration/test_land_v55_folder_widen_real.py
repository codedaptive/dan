"""Real sparse-folder widening on zone reuse and request use, and a real cut's conftest.py.

Past 150 lines: every test here shares the one real-jj sandbox below.
"""
import importlib
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")

JJ = "/opt/homebrew/bin/jj"
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only"),
    pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed"),
]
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

    def configure(roots, generated=False, orchestrator_owns=None):
        manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                            + (f'orchestrator_owns = {json.dumps(orchestrator_owns)}\n' if orchestrator_owns else '')
                            + f'[land]\nv55 = true\nseed_index = false\nroot_files = {json.dumps(roots)}\n'
                            + ('generated = { "gen/out.json" = ["app/a.txt"] }\n' if generated else '')
                            + '[[lanes]]\nname = "app"\npath = "app"\nowns = ["app"]\ndeps = ["lib"]\n'
                            '[[lanes]]\nname = "lib"\npath = "lib"\n')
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


def test_cut_includes_conftest_and_imports_folder_module(sandbox):
    team = sandbox.configure([])
    sandbox.cut(team, "conftest", paths=["share/m.py", "tests/unit/t.py"])
    folder = Path(team.wo("conftest")["tree"])
    assert "tests/unit/conftest.py" in sandbox.jj(team, folder, "sparse", "list").splitlines()
    assert (folder / "tests/unit/conftest.py").is_file()
    result = subprocess.run(
        ["python3", "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests/unit/t.py"],
        cwd=folder, env=dict(os.environ, PYTHONPATH=str(sandbox.repo / "share")), capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_zone_reuse_widens_once_when_manifest_adds_root(sandbox):
    box = sandbox
    team = box.configure(["README.md"])
    box.cut(team, "first")
    zone = team.root / "zwt/app"
    assert set(box.jj(team, zone, "sparse", "list").splitlines()) == {"app", "lib", "README.md"}
    team = box.configure(["README.md", "temperare.toml"])
    calls = []
    real_run = subprocess.run

    def record(argv, **kwargs):
        calls.append((list(argv), kwargs.get("cwd")))
        return real_run(argv, **kwargs)

    with patch.object(cl.codeteam_jj.subprocess, "run", side_effect=record):
        box.cut(team, "second")
        assert any(argv[0] == JJ and "sparse" in argv and "set" in argv and cwd == str(zone)
                   for argv, cwd in calls)
        assert set(box.jj(team, zone, "sparse", "list").splitlines()) == {
            "app", "lib", "README.md", "temperare.toml"}
        calls.clear()
        box.cut(team, "third")
        assert not any(argv[0] == JJ and "sparse" in argv and "set" in argv and cwd == str(zone)
                       for argv, cwd in calls)
        assert any(argv[0] == JJ and "sparse" in argv and "set" in argv
                   and cwd == str(team.root / "wo/app/third") for argv, cwd in calls)


def test_request_widen_adds_new_root_without_other_zone_paths(sandbox):
    box = sandbox
    team = box.configure(["README.md"])
    box.cut(team, "narrow", paths=["app/a.txt", "README.md"])
    folder = Path(team.wo("narrow")["tree"])
    assert set(box.jj(team, folder, "sparse", "list").splitlines()) == {"app/a.txt", "README.md", "lib"}
    team = box.configure(["README.md", "temperare.toml"])
    cl.widen_request_folder(team, team.wo("narrow"), cl.jj_config(team))
    expected = {"app/a.txt", "README.md", "lib", "temperare.toml"}
    assert set(box.jj(team, folder, "sparse", "list").splitlines()) == expected
    assert set(team.wo("narrow")["paths"]) == expected


@pytest.mark.parametrize(
    ("paths", "edited", "orchestrator_owns", "expected"),
    [
        pytest.param(["app/a.txt", "README.md"], "app/a.txt", [], {"app/a.txt", "lib", "README.md", "gen/out.json"},
                     id="input-changed"),
        pytest.param(["app/a.txt", "README.md"], None, [], {"app/a.txt", "lib", "README.md"}, id="no-input-change"),
        pytest.param(["app/a.txt", "README.md"], "app/a.txt", ["gen/out.json"], {"app/a.txt", "lib", "README.md"},
                     id="orchestrator-owned"),
        pytest.param(["README.md"], "README.md", [], {"README.md", "lib"}, id="input-outside-folder-unchanged"),
    ],
)
def test_request_widen_adds_generated_files_for_changed_inputs(sandbox, paths, edited, orchestrator_owns, expected):
    team = sandbox.configure(["README.md"], generated=True, orchestrator_owns=orchestrator_owns)
    sandbox.cut(team, "generated", paths=paths)
    folder = Path(team.wo("generated")["tree"])
    if edited:
        (folder / edited).write_text("changed\n")
    cl.widen_request_folder(team, team.wo("generated"), cl.jj_config(team))
    assert set(sandbox.jj(team, folder, "sparse", "list").splitlines()) == expected
    assert set(team.wo("generated")["paths"]) == expected
