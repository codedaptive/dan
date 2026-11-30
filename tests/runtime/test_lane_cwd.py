import pytest

V55 = {"land": {"enabled": True, "v55": True}}


@pytest.mark.parametrize(
    ("manifest", "rec", "zone", "expected", "line"),
    [
        pytest.param(V55, {"path": "."}, "ready", "zone", False, id="v55-zone-ready"),
        pytest.param(V55, {"path": "."}, "missing", "lane_dir", True, id="v55-zone-missing"),
        pytest.param(V55, {"path": "."}, "bare", "lane_dir", True, id="v55-zone-bare-folder"),
        pytest.param(V55, {"path": "."}, "jj-no-git", "lane_dir", True, id="v55-zone-jj-without-git-file"),
        pytest.param(V55, {"path": "."}, "foreign-claude", "lane_dir", True, id="v55-zone-foreign-claude"),
        pytest.param(V55, {"path": "."}, "no-claude", "lane_dir", True, id="v55-zone-no-claude"),
        pytest.param({"land": {"enabled": True}}, {"path": "."}, "ready", "lane_dir", False, id="landing-not-v55"),
        pytest.param({}, {"path": "."}, "ready", "lane_wt", False, id="worktree-lane-root"),
        pytest.param({}, {"path": "pkg/app"}, "ready", "lane_wt/pkg/app", False, id="worktree-lane-path"),
        pytest.param({}, {"path": ".", "workdir": "/data/app"}, "missing", "/data/app", False, id="workdir-lane"),
    ],
)
def test_lane_cwd(runtime_codeteam, monkeypatch, capsys, tmp_path, manifest, rec, zone, expected, line):
    class FakeTeam:
        m = manifest
        root = tmp_path / "root"

        def lane_dir(self, name):
            return tmp_path / "root" / "workcrews" / name

    folder = tmp_path / "root" / "zwt" / "app"
    if zone != "missing":
        folder.mkdir(parents=True)
    if zone in ("ready", "jj-no-git", "foreign-claude", "no-claude"):
        (folder / ".jj").mkdir()
    if zone in ("ready", "foreign-claude", "no-claude"):
        (folder / ".git").write_text("gitdir: /repo/.git/worktrees/app\n")
    if zone == "ready":
        (folder / ".claude").mkdir()
        (folder / ".claude" / ".gitignore").write_text("*\n")
    if zone == "foreign-claude":
        (folder / ".claude").mkdir()
        (folder / ".claude" / "PROJECT.md").write_text("# project\n")
    monkeypatch.setattr(runtime_codeteam, "lane_wt", lambda t, name, r: tmp_path / "lanes" / name)
    paths = {
        "zone": tmp_path / "root" / "zwt" / "app",
        "lane_dir": tmp_path / "root" / "workcrews" / "app",
        "lane_wt": tmp_path / "lanes" / "app",
        "lane_wt/pkg/app": tmp_path / "lanes" / "app" / "pkg" / "app",
    }

    got = runtime_codeteam.lane_cwd(FakeTeam(), "app", rec)

    assert got == paths.get(expected, runtime_codeteam.Path(expected))
    err = capsys.readouterr().err.splitlines()
    if line:
        assert len(err) == 1 and str(tmp_path / "root" / "zwt" / "app") in err[0]
    else:
        assert err == []
