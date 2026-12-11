"""The v5.5 seat command contract."""
import importlib
import json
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


@pytest.mark.parametrize("session,change,all_flag,waiting,allowed", [
    pytest.param(None, None, False, "waiting", True, id="allowed-unset-batch"),
    pytest.param(None, "other", False, "waiting", True, id="allowed-unset-named"),
    pytest.param("", None, False, "waiting", True, id="allowed-empty-batch"),
    pytest.param("", "other", False, "waiting", True, id="allowed-empty-named"),
    pytest.param("Builder-X", None, False, "waiting", True, id="allowed-integrator-batch"),
    pytest.param("Builder-X", None, True, "waiting", True, id="allowed-integrator-all"),
    pytest.param("Builder-X", "other", False, "waiting", True, id="allowed-integrator-named"),
    pytest.param("Orc-Custom", None, False, "waiting", True, id="allowed-orchestrator-no-args"),
    pytest.param("Orc-Custom", None, True, "waiting", True, id="allowed-orchestrator-all"),
    pytest.param("Orc-Custom", None, False, "absent", False, id="orchestrator-no-landing"),
    pytest.param("Orc-Custom", None, True, "started", False, id="orchestrator-after-g7"),
    pytest.param("Orc-Custom", "other", False, "waiting", False, id="orchestrator-named"),
    pytest.param("orc", None, True, "waiting", False, id="unconfigured-orchestrator"),
    pytest.param("Kong", None, True, "waiting", False, id="kong-batch"),
    pytest.param("Kong", "other", False, "waiting", False, id="kong-named"),
    pytest.param("Coord-land", None, True, "waiting", False, id="coordinator-batch"),
    pytest.param("Coord-land", "other", False, "waiting", False, id="coordinator-named"),
])
def test_land_change_refuses_seat(tmp_path, monkeypatch, capsys, session, change, all_flag, waiting, allowed):
    with setup.v55_team(tmp_path, cl, land_extra='orchestrator = "Orc-Custom"\n') as initial:
        with initial.manifest.open("a") as manifest:
            manifest.write('\n[[assistants]]\nname = "Builder-X"\nagent = "integration-builder"\n')
        team = cl.Team(initial.manifest)
        landing = team.dir / cl.LANDING_FILE
        rec = {"change_id": "waiting"}
        if waiting == "started":
            rec["g7_started"] = "2026-01-01T00:00:00Z"
        record = json.dumps(rec)
        if waiting != "absent":
            landing.write_text(record)
        if allowed:
            (team.dir / cl.POSITIONS_FILE).write_text('{"refs": {}}')
            (team.dir / cl.STOPPED_FILE).touch()
        if session is None:
            monkeypatch.delenv("CODETEAM_SESSION", raising=False)
        else:
            monkeypatch.setenv("CODETEAM_SESSION", session)
        with pytest.raises(SystemExit) as exc:
            cl.cmd_land_change(team, SimpleNamespace(change=change, all=all_flag))
        assert exc.value.code == 5
        output = capsys.readouterr()
        assert len(output.err.splitlines()) == 1
        if allowed:
            assert "v55 guard holds landings" in output.err
            assert "Builder-X" not in output.err
        else:
            assert "Builder-X" in output.err
        assert landing.read_text() == record if waiting != "absent" else not landing.exists()


@pytest.mark.parametrize("session,allowed,integrator", [
    pytest.param(None, True, True, id="allowed-unset"),
    pytest.param("", True, True, id="allowed-empty"),
    pytest.param("Builder-X", True, True, id="allowed-integrator"),
    pytest.param("Kong", False, True, id="kong"),
    pytest.param("Coord-land", False, True, id="coordinator"),
    pytest.param("Orc-Custom", False, True, id="orchestrator"),
    pytest.param("orc", False, True, id="unconfigured-orchestrator"),
    pytest.param("Kong", False, False, id="no-integrator"),
])
def test_land_verdict_refuses_seat(tmp_path, monkeypatch, capsys, session, allowed, integrator):
    with setup.v55_team(tmp_path, cl, land_extra='orchestrator = "Orc-Custom"\n') as initial:
        if integrator:
            with initial.manifest.open("a") as manifest:
                manifest.write('\n[[assistants]]\nname = "Builder-X"\nagent = "integration-builder"\n')
        team = cl.Team(initial.manifest)
        landing = team.dir / cl.LANDING_FILE
        record = json.dumps({"change_id": "waiting", "g7_check_again": True})
        landing.write_text(record)
        if session is None:
            monkeypatch.delenv("CODETEAM_SESSION", raising=False)
        else:
            monkeypatch.setenv("CODETEAM_SESSION", session)
        with pytest.raises(SystemExit) as exc:
            cl.cmd_land_verdict(team, SimpleNamespace(change=None, verdict="pass", failure=None))
        assert exc.value.code == 5
        output = capsys.readouterr()
        assert len(output.err.splitlines()) == 1
        if allowed:
            assert "failed compile steps wait to run once more" in output.err
            assert "Builder-X" not in output.err
        else:
            assert ("Builder-X" if integrator else "the integrator") in output.err
        assert landing.read_text() == record


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
