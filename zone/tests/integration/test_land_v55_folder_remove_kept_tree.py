"""Remove a request folder after jj has forgotten its workspace, for a retired or a live record."""
import importlib
import json
import os
from pathlib import Path
import shutil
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


@pytest.mark.parametrize("case", ["force", "no-force", "force-guard-refuses",
                                  "zit-kept", "foreign-repo", "workspace-listed",
                                  "cache-only", "codegraph-only", "build-only", "other-file"])
def test_folder_remove_kept_tree(tmp_path, monkeypatch, capsys, case):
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
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True)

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
    retired = team.dir / "wo" / "w.retired.json"
    if case == "zit-kept":
        rec["joined"] = "2026-11-22 12:00"
        team.wo_file("w").write_text(json.dumps(rec))
    elif case not in ("cache-only", "codegraph-only", "build-only", "other-file"):
        rec["retired"] = "2026-11-22 12:00"
        rec["retired_reason"] = "open at the v5.5 switch; its tree is kept"
        retired.write_text(json.dumps(rec))
        team.wo_file("w").unlink()
    if case != "workspace-listed":
        subprocess.run([JJ, "workspace", "forget", rec["workspace"]], cwd=team.repo,
                       env=dict(os.environ, JJ_CONFIG=str(cl.jj_config(team))),
                       check=True, capture_output=True, text=True)
    tree = Path(rec["tree"])
    assert tree.is_dir()
    assert (tree / ".jj").is_dir()
    if case != "workspace-listed":
        assert not (tree / ".git").exists()

    if case in ("cache-only", "codegraph-only", "build-only", "other-file"):
        shutil.rmtree(tree)
        cache = tree / {"codegraph-only": ".codegraph", "build-only": "target"}.get(case, ".pytest_cache")
        cache.mkdir(parents=True)
        (cache / "state").write_text("cache\n")
        if case == "other-file":
            (tree / "notes.txt").write_text("keep this\n")
        error = None
        try:
            cl.cmd_folder_remove(team, SimpleNamespace(wo="w", force=False))
        except SystemExit as exc:
            error = exc
        assert error is None, f"folder-remove raised {error!r}"
        assert not team.wo_file("w").exists()
        result = json.loads(retired.read_text())
        if case in ("cache-only", "codegraph-only", "build-only"):
            assert result.get("removed_by") == "folder-remove"
            assert not tree.exists()
        else:
            assert result["retired"] and "removed_by" not in result
            assert (tree / "notes.txt").read_text() == "keep this\n"
        return

    if case == "zit-kept":
        original = team.wo_file("w").read_bytes()
        capsys.readouterr()
        error = None
        try:
            cl.remove_joined(team, "app", cl.jj_config(team))
        except (Exception, SystemExit) as exc:
            error = exc
        assert error is None, f"remove_joined raised {error!r}"
        assert tree.is_dir()
        assert team.wo_file("w").read_bytes() == original
        assert not retired.exists()
        assert "kept w" in capsys.readouterr().out
        return
    if case in ("foreign-repo", "workspace-listed"):
        if case == "foreign-repo":
            subprocess.run([JJ, "git", "init", "foreign"], cwd=tmp_path,
                           check=True, capture_output=True, text=True)
            (tree / ".jj" / "repo").write_text(str(tmp_path / "foreign" / ".jj" / "repo"))
        with pytest.raises(SystemExit) as exc:
            cl.remove_kept_tree(team, rec, cl.jj_config(team))
        assert exc.value.code != 0
        assert tree.is_dir()
        assert (tree / "app" / "a.txt").read_text() == "seed\n"
        assert (tree / ".jj" / "repo").is_file()
        return
    original = retired.read_bytes()

    if case == "force":
        cl.cmd_folder_remove(team, SimpleNamespace(wo="w", force=True))
        assert not tree.exists()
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


@pytest.mark.parametrize("entry", [".codegraph", ".pytest_cache", "target", "notes.txt"])
def test_folder_remove_recreated_tree(tmp_path, monkeypatch, entry):
    with setup.v55_team(tmp_path, cl) as team:
        cl.cmd_wo_cut(team, SimpleNamespace(zone="app", wo="w", paths=None, staff_as_orc=False))
        tree = Path(team.wo("w")["tree"])
        remove = cl.codeteam_jj.remove_folder

        def recreate(*args, **kwargs):
            remove(*args, **kwargs)
            tree.mkdir(parents=True, exist_ok=True)
            if entry == "notes.txt":
                (tree / entry).write_text("keep this\n")
            else:
                (tree / entry).mkdir()

        monkeypatch.setattr(cl.codeteam_jj, "remove_folder", recreate)
        error = None
        try:
            cl.cmd_folder_remove(team, SimpleNamespace(wo="w", force=True))
        except SystemExit as exc:
            error = exc
        if entry == "notes.txt":
            assert error is not None and error.code != 0
            assert (tree / entry).read_text() == "keep this\n"
            assert team.wo_file("w").exists()
            assert not (team.dir / "wo" / "w.retired.json").exists()
        else:
            assert error is None
            assert not tree.exists()
            assert not team.wo_file("w").exists()
            assert json.loads((team.dir / "wo" / "w.retired.json").read_text())["removed_by"] == "folder-remove"


@pytest.mark.parametrize("record,entry,kept,reported", [
    ("none", ".codegraph", False, False),
    ("retired", "target", False, False),
    ("landed", ".pytest_cache", False, False),
    ("live", ".codegraph", True, False),
    ("none", "notes.txt", True, True),
])
def test_queue_maintenance_folder_shells(tmp_path, capsys, record, entry, kept, reported):
    with setup.v55_team(tmp_path, cl) as team:
        cl.cmd_wo_cut(team, SimpleNamespace(zone="app", wo="w", paths=None, staff_as_orc=False))
        rec = team.wo("w")
        tree = Path(rec["tree"])
        subprocess.run([JJ, "workspace", "forget", rec["workspace"]], cwd=team.repo,
                       env=dict(os.environ, JJ_CONFIG=str(cl.jj_config(team))),
                       check=True, capture_output=True, text=True)
        shutil.rmtree(tree)
        tree.mkdir()
        if entry == "notes.txt":
            (tree / entry).write_text("keep this\n")
        else:
            (tree / entry).mkdir()
        if record == "none":
            team.wo_file("w").unlink()
        elif record != "live":
            team.wo_file("w").rename(team.dir / "wo" / f"w.{record}.json")
        capsys.readouterr()
        cl.queue_maintenance(team, once=False, last_house=0, last_clean=0)
        lines = capsys.readouterr().out.splitlines()
        assert tree.exists() is kept
        assert sum(str(tree) in line for line in lines) == int(reported)
        if entry == "notes.txt":
            assert (tree / entry).read_text() == "keep this\n"
