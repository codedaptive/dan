"""The v5.5 seat command contract."""
import importlib
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "tests" / "integration"))
from quiet_seed import quiet_seed

setup = importlib.import_module("land-v55-setup")

ROOT = Path(__file__).resolve().parents[3]
cl = setup.load_entry("cl_v55_seat")
import codeteam_jj as jj


def git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout


def build_seed(repo: Path) -> None:
    repo.mkdir()
    with patch.dict(os.environ, {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull}):
        git(repo, "init", "-q", "-b", "main")
        quiet_seed(repo)
        (repo / "app").mkdir()
        (repo / "app" / "a.txt").write_text("original\n")
        git(repo, "add", ".")
        git(repo, "-c", "user.name=fixture", "-c", "user.email=fixture@local", "commit", "-qm", "initial")
        git(repo, "branch", "integration")


# No request worktree is shared between cases.
SEED = tempfile.TemporaryDirectory(prefix="land-v55-seat-seed-", dir=ROOT)
SEED_REPO = Path(SEED.name) / "repo"
build_seed(SEED_REPO)


@pytest.fixture
def case_path():
    with tempfile.TemporaryDirectory(prefix="case-", dir=SEED.name) as tmp:
        yield Path(tmp)


@pytest.fixture
def seat(case_path, monkeypatch):
    tmp_path = case_path
    repo = tmp_path / "repo"
    shutil.copytree(SEED_REPO, repo)
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(home / "gitconfig"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[land]\nv55 = true\nseed_index = false\n'
                        '[[lanes]]\nname = "app"\npath = "app"\n')
    team = cl.Team(manifest)
    calls = []

    def fake(argv, **kwargs):
        calls.append(tuple(argv))
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(jj, "subprocess", SimpleNamespace(run=fake, DEVNULL=subprocess.DEVNULL))
    return SimpleNamespace(team=team, calls=calls, manifest=manifest)


def request(seat, name="w"):
    team = seat.team
    tree = team.root / "wo" / "app" / name
    tree.parent.mkdir(parents=True, exist_ok=True)
    git(team.repo, "worktree", "add", "-q", "--detach", str(tree), "main")
    rec = {"wo": name, "zone": "app", "tree": str(tree), "workspace": f"rwt-{name}",
           "bookmark": "zone/app", "paths": ["app"]}
    team.save_wo(rec)
    return rec


def invoke(fn, team, args):
    try:
        fn(team, SimpleNamespace(**args))
    except SystemExit as exc:
        return exc.code
    return 0


@pytest.mark.parametrize("name,args", [
    ("join", {"wo": "w"}), ("zit", {"zone": "app"}),
    ("squash", {"zone": "app", "message": None}),
    ("show", {"change": "X", "since_approval": False}),
    ("approve", {"change": "X", "commit": None}), ("would_merge", {"change": "X"}),
])
def test_switch_off_refuses_each_command(seat, capsys, name, args):
    seat.team.v55 = False
    assert invoke(getattr(cl, "cmd_" + name), seat.team, args) == 5
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"{name.replace('_', '-')} needs [land] v55\n"
    assert seat.calls == []
    assert not (seat.team.dir / "jj-config.toml").exists()


def test_join_refuses_uncommitted_sparse_changes(seat, capsys):
    rec = request(seat)
    (Path(rec["tree"]) / "app" / "a.txt").write_text("changed\n")
    assert invoke(cl.cmd_join, seat.team, {"wo": "w"}) == 5
    assert capsys.readouterr() == ("", f"join w: uncommitted changes in {rec['tree']}; commit them (ccwuji save) first\n M app/a.txt\n")
    assert seat.calls == []


def test_join_refuses_non_request(seat, capsys):
    seat.team.save_wo({"wo": "w", "zone": "app"})
    assert invoke(cl.cmd_join, seat.team, {"wo": "w"}) == 5
    assert capsys.readouterr() == ("", "w is not a request folder\n")
    assert seat.calls == []


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
