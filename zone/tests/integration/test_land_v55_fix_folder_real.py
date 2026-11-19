"""Fix folders on moved squashes with real jj and a throwaway repository."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

import pytest


pytestmark = [
    pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration", reason="integration group only"),
    pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed"),
]
ROOT = Path(__file__).resolve().parents[3]
spec = importlib.util.spec_from_file_location("fix_folder_real_sandbox", ROOT / "zone/tests/validation/test_codeteam_jj_real.py")
real = importlib.util.module_from_spec(spec)
spec.loader.exec_module(real)
sandbox = real.sandbox
jj = real.jj_folders


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    monkeypatch.setenv("SSH_AUTH_SOCK", str(tmp_path / "ssh.sock"))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", str(tmp_path / "queue"))
    monkeypatch.delenv("CODETEAM_BUILDQ_LAUNCH", raising=False)


@pytest.fixture
def moved(sandbox):
    box = sandbox
    box.initialize()
    box.jj("bookmark", "create", "zone/test", "-r", "main")
    (box.root / "zwt").mkdir()
    zone = box.root / "zwt/test"
    jj.add_zone_folder(box.repo, zone, "zone-folder", "zone/test", ["zone"], config=box.config)
    (zone / "zone/src/widget.py").write_text("VALUE = 'first work'\n")
    real._record(box, zone, "zone/test", "first work")
    made = jj.squash(box.repo, zone, "main", "zone/test", "original squash", config=box.config)
    real._advance_local_base(box)
    result = jj.move_zones(box.repo, "main", {"zone/test": zone}, config=box.config)["zone/test"]
    assert result.status == "moved"
    current = box.commit_id("zone/test", cwd=zone)
    assert current != made.commit_id
    return box, zone, made, current


def visible(box, change):
    return box.jj("log", "--no-graph", "-r", f"change_id({change})", "-T", 'commit_id ++ "\\n"').splitlines()


@pytest.mark.parametrize("revision", ["change", "old-commit"])
def test_moved_squash_fix_folder_has_one_visible_commit(moved, revision):
    box, zone, made, current = moved
    ref = made.change_id if revision == "change" else made.commit_id
    change, commit, folder, name = jj.fix_folder(box.repo, box.root, ref, ["zone"], config=box.config)
    assert change == made.change_id
    assert commit == current
    assert folder == box.root / ("fix-" + made.change_id[:12])
    assert name == folder.name
    assert folder.is_dir()
    assert box.commit_id("@-", cwd=folder) == current
    assert (folder / "zone/src/widget.py").read_text() == "VALUE = 'first work'\n"
    assert not (folder / "other/hidden.txt").exists()
    assert visible(box, made.change_id) == [current]


def test_divergent_squash_is_refused_without_workspace(moved):
    box, zone, made, current = moved
    box.jj("workspace", "add", str(box.root / "stale"), "--name", "stale", "-r", made.commit_id)
    before = visible(box, made.change_id)
    assert set(before) == {made.commit_id, current}
    workspaces = box.jj("workspace", "list")
    with pytest.raises(jj.Divergent) as caught:
        jj.fix_folder(box.repo, box.root, made.change_id, ["zone"], config=box.config)
    assert all(part in str(caught.value) for part in (made.change_id, made.commit_id, current, "fix-folder"))
    assert not (box.root / ("fix-" + made.change_id[:12])).exists()
    assert box.jj("workspace", "list") == workspaces
    assert set(visible(box, made.change_id)) == {made.commit_id, current}


def test_command_cuts_folder_at_moved_change(moved, monkeypatch, capsys):
    box, zone, made, current = moved
    loader = importlib.machinery.SourceFileLoader("cl_fix_folder_real", str(ROOT / "bin/codeteam-land"))
    cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
        loader.exec_module(cl)
    monkeypatch.setattr(cl, "jj_config", lambda team: box.config)
    monkeypatch.setattr(cl, "guard_ledger", lambda team: None)
    box.jj("bookmark", "create", "zone/other", "-r", "main")
    other = box.root / "zwt/other"
    jj.add_zone_folder(box.repo, other, "other-folder", "zone/other", ["other"], config=box.config)
    (other / "other/hidden.txt").write_text("other zone work\n")
    real._record(box, other, "zone/other", "other zone work")
    other_squash = jj.squash(box.repo, other, "main", "zone/other", "other squash", config=box.config)
    assert other_squash.change_id != made.change_id
    team = SimpleNamespace(repo=box.repo, root=box.root,
                           m={"guard": "Kong", "base": "main", "lanes": [
                               {"name": "other", "path": "other"}, {"name": "test", "path": "zone"}]},
                           zones={"other": ["other"], "test": ["zone/src"]}, v55=True,
                           c=lambda key, default: default)
    assert cl.zone_squash(team, "other", box.config) == other_squash.change_id
    assert cl.zone_squash(team, "test", box.config) == made.change_id
    cl.cmd_fix_folder(team, SimpleNamespace(change=made.change_id))
    folder = box.root / "exchange/Kong" / ("fix-" + made.change_id[:12])
    assert folder.is_dir()
    assert box.commit_id("@-", cwd=folder) == current
    assert (folder / "zone/src/widget.py").read_text() == "VALUE = 'first work'\n"
    assert not (folder / "zone/deps/helper.py").exists()
    assert not (folder / "other/hidden.txt").exists()
    assert visible(box, made.change_id) == [current]
    assert str(folder) in capsys.readouterr().out
