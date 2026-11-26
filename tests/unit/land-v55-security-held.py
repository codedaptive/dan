"""Security findings survive joined folders and are raised on removal and publish."""
import importlib
import json
import shutil
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_security_held")


@pytest.fixture
def team(tmp_path, monkeypatch):
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{tmp_path / "repo"}"\nworktree_root = "{tmp_path / "team"}"\n'
                        '[[lanes]]\nname = "land"\npath = "bin"\n[land]\nv55 = true\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    findings = [{"where": "bin/x.py:12", "severity": 2, "owner": "land", "text": "token in log",
                 "wo": "agent-w1", "kind": "security", "reason": "code-wrong"},
                {"where": "bin/y.py:3", "owner": "land", "wo": "agent-w1", "kind": "comment",
                 "severity": None, "text": "comment", "reason": "comment-false"}]
    monkeypatch.setattr(cl, "zone_tool", lambda: SimpleNamespace(review_findings=lambda folder: findings))
    return team


def assert_raise(team):
    team.notify.assert_called_once()
    to, kind, text = team.notify.call_args.args
    assert (to, kind) == (team.c("orchestrator", "orc"), "NOTE")
    assert all(part in text for part in ("sev 2", "bin/x.py:12", "owner land", "agent-w1"))


@pytest.mark.parametrize("joined,fails", [(True, False), (False, False), (True, True)],
                         ids=["joined", "not-joined", "joined-removal-dies"])
def test_remove_request_tree(team, tmp_path, monkeypatch, joined, fails):
    tree = tmp_path / "request"
    tree.mkdir()
    rec = {"wo": "agent-w1", "zone": "land", "tree": str(tree), "workspace": "workspace-w1"}
    if joined:
        rec["joined"] = "2026-11-24"
    held = team.dir / "security-held" / "land.jsonl"
    if fails:
        def remove(*args, **kwargs):
            assert any(json.loads(line)["where"] == "bin/x.py:12" for line in held.read_text().splitlines())
            raise SystemExit(1)
        monkeypatch.setattr(cl.codeteam_jj, "remove_folder", remove)
        with pytest.raises(SystemExit) as exc:
            cl.remove_request_tree(team, rec, tmp_path / "config")
        assert exc.value.code == 1
        assert tree.exists()
        assert not held.exists() or all(json.loads(line)["where"] != "bin/x.py:12"
                                        for line in held.read_text().splitlines())
        return
    monkeypatch.setattr(cl.codeteam_jj, "remove_folder", lambda *args, **kwargs: shutil.rmtree(tree))
    cl.remove_request_tree(team, rec, tmp_path / "config")
    assert not tree.exists()
    if joined:
        assert held.exists(), "joined security finding not held"
        rows = [json.loads(line) for line in held.read_text().splitlines()]
        assert len(rows) == 1
        assert {key: rows[0][key] for key in ("where", "severity", "owner", "text", "wo")} == {
            "where": "bin/x.py:12", "severity": 2, "owner": "land", "text": "token in log", "wo": "agent-w1"}
    else:
        assert not held.exists()
    assert_raise(team)


@pytest.mark.parametrize("wo", ["agent-w1"])
def test_cmd_wo_retire(team, tmp_path, monkeypatch, wo):
    tree = tmp_path / "request"
    tree.mkdir()
    (tree / ".git").touch()
    team.save_wo({"wo": wo, "zone": "land", "tree": str(tree), "branch": "wo/land/agent-w1"})
    monkeypatch.setattr(cl, "entry_path", lambda *args: None)
    monkeypatch.setattr(cl, "out", lambda *args: str(tmp_path) if args[1] == "rev-parse" else "")
    def git(repo, *args, **kwargs):
        if args[:2] == ("worktree", "remove"):
            shutil.rmtree(tree)
        return SimpleNamespace(returncode=0, stdout="", stderr="")
    monkeypatch.setattr(cl, "git", git)
    cl.cmd_wo_retire(team, SimpleNamespace(wo=wo, force=False, reason=None))
    assert not tree.exists()
    assert not (team.dir / "security-held" / "land.jsonl").exists()
    assert_raise(team)


@pytest.mark.parametrize("change", ["change-1"])
def test_publish_landing(team, tmp_path, monkeypatch, change):
    held = team.dir / "security-held" / "land.jsonl"
    held.parent.mkdir()
    held.write_text(json.dumps({"where": "bin/x.py:12", "severity": 2, "owner": "land",
                                "text": "token in log", "wo": "agent-w1", "kind": "security",
                                "reason": "code-wrong", "time": "2026-11-24"}) + "\n")
    monkeypatch.setattr(cl.codeteam_jj, "publish", Mock(return_value="target"))
    monkeypatch.setattr(cl, "recorded_positions", Mock(return_value={"refs/heads/main": "base"}))
    for name in ("record_positions", "mark_approval_published", "ask_review", "move_zones_onto", "move_live_checkout"):
        monkeypatch.setattr(cl, name, Mock())
    monkeypatch.setattr(cl, "reach", Mock(return_value=[]))
    monkeypatch.setattr(cl, "v55_zones", lambda team: ["land"])
    monkeypatch.setattr(cl, "zone_coordinator", lambda team, zone: "land-coord")
    (team.dir / cl.LANDING_FILE).write_text("{}")
    rec = {"change_id": change, "zone": "land", "commit": "S1", "position": "landed0", "base": "base0", "changed": ["bin/x.py"]}
    cl.publish_landing(team, change, rec, tmp_path, tmp_path / "config")
    rows = cl.load_findings(team, change)
    assert len(rows) == 1, "held security finding not filed"
    assert {key: rows[0][key] for key in ("kind", "where", "severity", "wos")} == {
        "kind": "security", "where": "bin/x.py:12", "severity": 2, "wos": ["agent-w1"]}
    assert any(call.args[:2] == ("land-coord", "REQUEST") and call.args[2].startswith("FIX-FORWARD")
               for call in team.notify.call_args_list)
    assert not held.exists() or not held.read_text().splitlines()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
