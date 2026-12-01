"""Lane cwd selection uses real team configuration and zone folder readiness."""
import json
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("land", "rec", "zone", "expected", "fallback"),
    [
        pytest.param("[land]\nenabled = true\nv55 = true\n", {"path": "."}, "missing",
                     "root/workcrews/app", ("root/zwt/app", "root/workcrews/app"), id="v55-zone-missing"),
        pytest.param("[land]\nenabled = true\nv55 = true\n", {"path": "."}, "bare",
                     "root/workcrews/app", ("root/zwt/app", "root/workcrews/app"), id="v55-zone-bare-folder"),
        pytest.param("[land]\nenabled = true\nv55 = true\n", {"path": "."}, "jj-no-git",
                     "root/workcrews/app", ("root/zwt/app", "root/workcrews/app"), id="v55-zone-jj-without-git-file"),
        pytest.param("[land]\nenabled = true\nv55 = true\n", {"path": "."}, "foreign-claude",
                     "root/workcrews/app", ("root/zwt/app", "root/workcrews/app"), id="v55-zone-foreign-claude"),
        pytest.param("[land]\nenabled = true\nv55 = true\n", {"path": "."}, "no-claude",
                     "root/workcrews/app", ("root/zwt/app", "root/workcrews/app"), id="v55-zone-no-claude"),
        pytest.param("[land]\nenabled = true\nv55 = true\n", {"path": "."}, "ready",
                     "root/zwt/app", None, id="v55-zone-ready"),
        pytest.param("[land]\nenabled = true\n", {"path": "."}, "ready",
                     "root/workcrews/app", None, id="landing-not-v55"),
        pytest.param("", {"path": "."}, "ready", "root/workcrews/app/repo-exchange-app", None,
                     id="worktree-lane-root"),
        pytest.param("", {"path": "pkg/app"}, "ready", "root/workcrews/app/repo-exchange-app/pkg/app", None,
                     id="worktree-lane-path"),
        pytest.param("", {"path": ".", "workdir": "/data/app"}, "missing", "/data/app", None,
                     id="workdir-lane"),
    ],
)
def test_lane_cwd(runtime_codeteam, monkeypatch, capsys, tmp_path, land, rec, zone, expected, fallback):
    monkeypatch.setenv("HOME", str(tmp_path))
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "p"\nrepo = {json.dumps(str(tmp_path / "repo"))}\nbase = "main"\n'
        f'repo_name = "repo"\nworktree_root = {json.dumps(str(tmp_path / "root"))}\n' + land
    )
    folder = tmp_path / "root" / "zwt" / "app"
    if zone != "missing":
        folder.mkdir(parents=True)
    if zone in ("ready", "jj-no-git", "foreign-claude", "no-claude"):
        (folder / ".jj").mkdir()
    if zone in ("ready", "foreign-claude", "no-claude"):
        (folder / ".git").write_text("gitdir: /repo/.git/worktrees/app\n")
    if zone in ("ready", "foreign-claude"):
        (folder / ".claude").mkdir()
    if zone == "ready":
        (folder / ".claude" / ".gitignore").write_text("*\n")
    if zone == "foreign-claude":
        (folder / ".claude" / "PROJECT.md").write_text("# project\n")

    team = runtime_codeteam.Team(manifest)
    got = runtime_codeteam.lane_cwd(team, "app", rec)
    out, err = capsys.readouterr()
    assert got == tmp_path / Path(expected)
    assert out.splitlines() == [] and err.splitlines() == []

    got_fallback = runtime_codeteam.zone_fallback(team, "app", rec)
    out, err = capsys.readouterr()
    assert got_fallback == (tuple(tmp_path / p for p in fallback) if fallback else None)
    assert out.splitlines() == [] and err.splitlines() == []
