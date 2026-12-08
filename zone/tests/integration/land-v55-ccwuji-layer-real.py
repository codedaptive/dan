"""History-ccwuji contracts for land's repository layer that run real git: the zone folder's add lock and a folder's
last activity read from its git history."""
import importlib
import os
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_ccwuji_layer", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


def test_ensure_zone_folder_ccwuji(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@local",
                    "commit", "--allow-empty", "-m", "initial"], check=True, capture_output=True)
    team = SimpleNamespace(repo=repo, root=tmp_path / "team", m={"base": "main"},
                           zones={"app": ["app"]}, c=lambda key, default: False if key == "seed_index" else default)
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value="ccwuji"))
    monkeypatch.setattr(cl.codeteam_jj, "add_zone_folder", Mock(side_effect=lambda repo, folder, *a, **kw: folder.mkdir()))
    monkeypatch.setattr(cl.codeteam_tm, "build_dirs", Mock(return_value=[]))
    monkeypatch.setattr(cl.codeteam_tm, "exclude", Mock())
    result = cl.ensure_zone_folder(team, "app", tmp_path / "config.toml")

    assert result == (team.root / "zwt" / "app", "zone/app")
    assert (repo / ".git" / "codeteam-folder-add.lock").is_file()


def test_folder_last_activity_ccwuji(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-b", "main", str(repo)], check=True, capture_output=True)
    env = dict(os.environ, GIT_AUTHOR_DATE="2000-01-01T00:00:00+0000", GIT_COMMITTER_DATE="2000-01-01T00:00:00+0000")
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c", "user.email=test@local",
                    "commit", "--allow-empty", "-m", "initial"], check=True, capture_output=True, env=env)
    jj = Mock(return_value=SimpleNamespace(stdout="2000000000"))
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value="ccwuji"))
    monkeypatch.setattr(cl.codeteam_jj, "_jj", jj)

    result = cl.folder_last_activity(repo, tmp_path / "config.toml")

    assert (result, jj.call_count) == (946684800.0, 0)


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
