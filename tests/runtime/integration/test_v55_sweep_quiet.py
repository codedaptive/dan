"""A v5.5 sweep stays quiet when the standing lane tree is absent."""
import os
import subprocess


def test_v55_sweep_missing_lane_tree_is_quiet(runtime_codeteam, monkeypatch, tmp_path, capfd):
    home = tmp_path / "home"
    home.mkdir()
    for key in list(os.environ):
        if key.startswith(("CODETEAM_", "HERDR_", "GIT_")) or key == "SSH_AUTH_SOCK":
            monkeypatch.delenv(key)
    for key, value in {
        "HOME": str(home), "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_AUTHOR_NAME": "test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
        "GIT_COMMITTER_NAME": "test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
    }.items():
        monkeypatch.setenv(key, value)

    repo = tmp_path / "repo"
    root = tmp_path / "team"
    lane = root / "workcrews" / "data"
    lane.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "gc.auto=0", "-c", "maintenance.auto=false",
                    "commit", "-q", "--allow-empty", "-m", "base"], check=True)
    subprocess.run(["git", "-C", str(repo), "worktree", "add", "-q", "-b", "lane/data",
                    str(lane / "other"), "main"], check=True)
    (repo / ".jj").mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'product = "p"\nrepo = "{repo}"\nbase = "main"\nworktree_root = "{root}"\n'
                        '[[lanes]]\nname = "data"\n[land]\nenabled = true\nv55 = true\n')
    ct = runtime_codeteam
    monkeypatch.setattr(ct, "_CWDS", [])
    ct.sweep_builds_and_units(ct.Team(str(manifest)), {"lanes": {"data": {}}}, dry_run=False, builds_only=False)
    captured = capfd.readouterr()
    assert "fatal:" not in captured.out + captured.err
