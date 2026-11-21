import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[3] / "share" / "claude-hooks"
sys.path.insert(0, str(HOOKS))
import orc_package_refusal


@pytest.fixture
def team(tmp_path, monkeypatch):
    root = tmp_path / "team-x"
    repo = tmp_path / "repo"
    (root / "team").mkdir(parents=True)
    (repo / ".git").mkdir(parents=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text(f"worktree_root = {json.dumps(str(root))}\nrepo = {json.dumps(str(repo))}\n")
    lanes = {"Widget": {"path": "packages/widget"}}
    fake = types.ModuleType("lane_walls")
    fake.ORCHESTRATOR = "orchestrator"
    fake.Walls = object
    fake.load_walls = lambda **kwargs: types.SimpleNamespace(lane="orc", lanes=lanes)
    fake.refused_by = lambda rel, walls: "Widget" if rel == "packages/widget" or rel.startswith("packages/widget/") else "orchestrator"
    monkeypatch.setitem(sys.modules, "lane_walls", fake)
    spec = importlib.util.spec_from_file_location("orc_package_refusal_zut", HOOKS / "orc_package_refusal.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return types.SimpleNamespace(root=root, repo=repo, manifest=manifest, home=tmp_path / "home", lanes=lanes,
                                 refuse=module.orc_package_refusal)


def package(root, path="packages/widget"):
    folder = root / path
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "Cargo.toml").touch()
    return folder


def test_work_order_tree_by_position_without_git_marker(team):
    top = team.root / "wo/orc/change"
    folder = package(top)
    reason = team.refuse(folder / "src/lib.rs", team.manifest, team.home)
    assert "packages/widget" in reason
    assert "Widget" in reason


def test_work_order_root_marker_is_not_a_package(team):
    top = team.root / "wo/orc/change"
    top.mkdir(parents=True)
    (top / "Cargo.toml").touch()
    assert team.refuse(top / "Cargo.toml", team.manifest, team.home) is None
