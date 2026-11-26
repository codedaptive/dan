import importlib
import json
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_joined_clean_move_test", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
ZoneMove = cl.codeteam_jj.ZoneMove


@pytest.mark.parametrize("joined,dirty,suffix,closed", [
    (True, False, "json", {"zone/training": {"a-b-conflict"}}),
    (True, True, "json", {}),
    (False, False, "json", {}),
    (True, False, "landed.json", {}),
    (True, False, "retired.json", {}),
], ids=["joined-clean", "joined-dirty", "not-joined", "landed", "retired"])
def test_joined_clean_move(tmp_path, monkeypatch, joined, dirty, suffix, closed):
    (tmp_path / "zwt/training").mkdir(parents=True)
    (tmp_path / "wo").mkdir()
    tree = tmp_path / "request"
    tree.mkdir()
    subprocess.run(["git", "init", "-q", str(tree)], check=True)
    (tree / "tracked").write_text("base\n")
    subprocess.run(["git", "-C", str(tree), "add", "tracked"], check=True)
    subprocess.run(["git", "-C", str(tree), "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "-qm", "base"], check=True)
    if dirty:
        (tree / "untracked").write_text("work\n")
    rec = {"wo": "a-b-conflict", "zone": "training", "workspace": "a-b-conflict", "tree": str(tree), "paths": ["."]}
    if joined:
        rec["joined"] = "now"
    (tmp_path / "wo" / f"request.{suffix}").write_text(json.dumps(rec))
    path = tmp_path / "v55-moves.json"
    path.write_text('{"training":"requests"}')
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=tmp_path / "repo", notify=Mock(),
                           c=lambda key, default: default)
    jj = SimpleNamespace(squash_out=Mock(return_value=None),
                         move_zones=Mock(return_value={"zone/training": ZoneMove("moved", {}, None, None, None)}))
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "widen_zone_folder", Mock())

    cl.move_zones_onto(team, "main", ["training"], tmp_path / "jj.toml")

    assert jj.move_zones.call_args.kwargs.get("closed", {}) == closed
    assert not path.exists()
