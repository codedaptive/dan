"""Sparse paths for v5.5 request folders."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_cut_paths", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def folders(tmp_path, monkeypatch):
    repo = tmp_path / "repo"
    (repo / "feature").mkdir(parents=True)
    (repo / "feature" / "z.py").touch()
    (repo / "feature" / "a.py").touch()
    (repo / "root-z.lock").touch()
    (repo / "root-a.lock").touch()
    team = SimpleNamespace(
        repo=repo, root=tmp_path,
        m={"lanes": [{"name": "app", "deps": ["lib", "tools"]}]},
        zones={"app": ["default/app"], "lib": ["deps/lib"], "tools": ["deps/tools"]},
        c=lambda key, default: {"root_files": ["shared.lock", "root-*.lock"]}.get(key, default),
        save_wo=Mock(),
    )
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path / "config"))
    monkeypatch.setattr(cl, "ensure_jj_repo", Mock())
    monkeypatch.setattr(cl, "ensure_zone_folder", Mock(side_effect=lambda team, zone, cfg:
                                                       (tmp_path / "zwt" / zone, f"zone/{zone}")))
    monkeypatch.setattr(cl, "root_links", Mock())
    monkeypatch.setattr(cl, "now", Mock(return_value="now"))
    monkeypatch.setattr(cl, "out", Mock(return_value="base"))
    monkeypatch.setattr(cl, "link_team_skills", Mock(return_value=([], [])))
    monkeypatch.setattr(cl, "codeteam_tm", SimpleNamespace(build_dirs=Mock(return_value=[]), exclude=Mock()))
    add = Mock()
    monkeypatch.setattr(cl.codeteam_jj, "add_request_folder", add)
    return SimpleNamespace(team=team, add=add)


def test_cut_with_own_paths_adds_deps_and_expanded_deduplicated_roots(folders):
    cl.wo_cut_folder(folders.team, "app", "ticket", ["feature/z.py", "shared.lock", "feature/*.py"])
    assert folders.team.save_wo.call_args.args[0]["paths"] == [
        "feature/z.py", "shared.lock", "feature/a.py", "deps/lib", "deps/tools", "root-a.lock", "root-z.lock"
    ]
    assert folders.add.call_args.args[5] == [
        "feature/z.py", "shared.lock", "feature/a.py", "deps/lib", "deps/tools", "root-a.lock", "root-z.lock"
    ]


def test_zone_paths_with_own_override(folders):
    assert cl.zone_folder_paths(folders.team, "app", own=["feature/z.py", "shared.lock", "feature/*.py"]) == [
        "feature/z.py", "shared.lock", "feature/a.py", "deps/lib", "deps/tools", "root-a.lock", "root-z.lock"
    ]


def test_cut_without_own_paths_uses_zone_defaults(folders):
    cl.wo_cut_folder(folders.team, "app", "ticket", None)
    assert folders.team.save_wo.call_args.args[0]["paths"] == [
        "default/app", "deps/lib", "deps/tools", "shared.lock", "root-a.lock", "root-z.lock"
    ]
    assert folders.add.call_args.args[5] == [
        "default/app", "deps/lib", "deps/tools", "shared.lock", "root-a.lock", "root-z.lock"
    ]


def test_zone_paths_without_own_uses_zone_defaults(folders):
    assert cl.zone_folder_paths(folders.team, "app") == [
        "default/app", "deps/lib", "deps/tools", "shared.lock", "root-a.lock", "root-z.lock"
    ]


def test_zone_paths_with_empty_own_uses_zone_defaults(folders):
    assert cl.zone_folder_paths(folders.team, "app", own=[]) == [
        "default/app", "deps/lib", "deps/tools", "shared.lock", "root-a.lock", "root-z.lock"
    ]


def test_orc_cut_without_own_paths_uses_whole_tree(folders):
    cl.wo_cut_folder(folders.team, "orc", "ticket", None)
    assert folders.team.save_wo.call_args.args[0]["paths"] == ["."]
    assert folders.add.call_args.args[5] == ["."]
    assert cl.zone_folder_paths(folders.team, "orc") == ["."]


def test_orc_cut_with_own_paths_keeps_them_exactly(folders):
    cl.wo_cut_folder(folders.team, "orc", "ticket", ["feature/*.py", "shared.lock", "shared.lock"])
    assert folders.team.save_wo.call_args.args[0]["paths"] == ["feature/*.py", "shared.lock", "shared.lock"]
    assert folders.add.call_args.args[5] == ["feature/*.py", "shared.lock", "shared.lock"]


def test_orc_zone_paths_with_own_keeps_them_exactly(folders):
    assert cl.zone_folder_paths(folders.team, "orc", own=["feature/*.py", "shared.lock", "shared.lock"]) == [
        "feature/*.py", "shared.lock", "shared.lock"
    ]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
