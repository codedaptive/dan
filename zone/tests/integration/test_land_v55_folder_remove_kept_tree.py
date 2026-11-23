"""Remove a kept retired request folder after jj has forgotten its workspace."""
import importlib
import json
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")
JJ = "/opt/homebrew/bin/jj"
pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="zone integration only"),
    pytest.mark.skipif(not Path(JJ).is_file(), reason="jj is not installed"),
]
cl = setup.load_entry("cl_folder_remove_kept_tree")


@pytest.mark.parametrize("case", ["force", "no-force", "force-guard-refuses"])
def test_folder_remove_kept_tree(tmp_path, monkeypatch, case):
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
        return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout

    git("init", "-q", "-b", "main")
    git("config", "user.name", "Fixture")
    git("config", "user.email", "fixture@local")
    git("config", "commit.gpgSign", "false")
    (repo / "app").mkdir()
    (repo / "app" / "a.txt").write_text("seed\n")
    git("add", ".")
    git("commit", "-qm", "seed")
    git("branch", "integration")
    git("branch", "landing")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                        '[land]\nv55 = true\nseed_index = false\n'
                        '[[lanes]]\nname = "app"\npath = "app"\nowns = ["app"]\n')
    team = cl.Team(manifest)
    cl.cmd_wo_cut(team, SimpleNamespace(zone="app", wo="w", paths=None, staff_as_orc=False))
    rec = team.wo("w")
    rec["retired"] = "2026-11-22 12:00"
    rec["retired_reason"] = "open at the v5.5 switch; its tree is kept"
    retired = team.dir / "wo" / "w.retired.json"
    retired.write_text(json.dumps(rec))
    team.wo_file("w").unlink()
    subprocess.run([JJ, "workspace", "forget", rec["workspace"]], cwd=team.repo,
                   env=dict(os.environ, JJ_CONFIG=str(cl.jj_config(team))),
                   check=True, capture_output=True, text=True)
    tree = Path(rec["tree"])
    assert tree.is_dir()
    assert (tree / ".jj").is_dir()
    assert not (tree / ".git").exists()
    original = retired.read_bytes()

    if case == "force":
        cl.cmd_folder_remove(team, SimpleNamespace(wo="w", force=True))
        assert not tree.exists()
        workspaces = subprocess.run([JJ, "--ignore-working-copy", "workspace", "list"], cwd=team.repo,
                                    env=dict(os.environ, JJ_CONFIG=str(cl.jj_config(team))),
                                    check=True, capture_output=True, text=True).stdout
        assert rec["workspace"] not in {line.split(":", 1)[0] for line in workspaces.splitlines()}
        worktrees = git("worktree", "list", "--porcelain")
        assert tree.resolve() not in {Path(line.removeprefix("worktree ")).resolve()
                                      for line in worktrees.splitlines() if line.startswith("worktree ")}
        result = json.loads(retired.read_text())
        assert result["retired"] == "2026-11-22 12:00"
        assert result["retired_reason"] == "open at the v5.5 switch; its tree is kept"
        assert result["removed_by"] == "folder-remove"
        assert result["folder_removed"]
    else:
        if case == "force-guard-refuses":
            tree.rename(tmp_path / "aside")
            tree.symlink_to(tmp_path / "aside", target_is_directory=True)
        with pytest.raises(SystemExit) as exc:
            cl.cmd_folder_remove(team, SimpleNamespace(wo="w", force=case == "force-guard-refuses"))
        assert exc.value.code != 0
        if case == "force-guard-refuses":
            assert tree.is_symlink()
        else:
            assert tree.is_dir()
        assert retired.read_bytes() == original
