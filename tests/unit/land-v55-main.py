import importlib
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_main", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("argv, cmd, attr, expected", [
    (["<manifest>", "wo-cut", "tooling", "X", "--paths", "tools", "--paths", "tools/AGENTS.md",
      "--paths", "scripts/repo_sync"], "cmd_wo_cut", "paths", ["tools", "tools/AGENTS.md", "scripts/repo_sync"]),
    (["<manifest>", "migrate", "adopt", "--only", "lane", "--only", "exchange"],
     "cmd_migrate", "only", ["lane", "exchange"]),
    (["<manifest>", "migrate", "adopt", "--known-failing", "app", "--known-failing", "lib"],
     "cmd_migrate", "known_failing", ["app", "lib"]),
])
def test_main_repeated_flags(monkeypatch, argv, cmd, attr, expected):
    monkeypatch.setattr(cl, "Team", lambda manifest, create: object())
    run = Mock()
    monkeypatch.setattr(cl, cmd, run)
    cl.main(argv)
    assert getattr(run.call_args.args[1], attr) == expected


@pytest.mark.parametrize("manifest", [pytest.param("~/m.toml", id="home-manifest")])
def test_team_home_manifest(monkeypatch, tmp_path, manifest):
    monkeypatch.setenv("HOME", str(tmp_path))
    cwd = tmp_path / "cwd"
    (cwd / "~").mkdir(parents=True)
    contents = 'repo = "~/repo"\nworktree_root = "~/worktrees"\n'
    (tmp_path / "m.toml").write_text(contents)
    (cwd / "~" / "m.toml").write_text(contents)
    monkeypatch.chdir(cwd)

    team = cl.Team(manifest, create=False)
    assert team.manifest == tmp_path / "m.toml"
    assert team.repo == tmp_path / "repo"
    assert team.root == tmp_path / "worktrees"


@pytest.mark.parametrize("queue_dir, expected", [pytest.param("~/q", "q", id="home-queue")])
def test_buildq_dir(monkeypatch, tmp_path, queue_dir, expected):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", queue_dir)
    assert cl.buildq_dir() == tmp_path / expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
