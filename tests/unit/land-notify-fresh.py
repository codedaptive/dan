"""Fresh review requests and ordinary notifications through the landing interface."""
import importlib.machinery
import importlib.util
import shlex
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader(
    "cl_notify_fresh_test", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def actual_team(tmp_path):
    team = object.__new__(cl.Team)
    team.manifest = tmp_path / "team manifest.toml"
    team.cfg = {}
    return team


def test_default_notify_fresh_argv(actual_team, monkeypatch):
    spawn = Mock()
    monkeypatch.setattr(cl, "spawn", spawn)
    actual_team.notify("Kong", "REQUEST", "two words", fresh=True)
    argv = shlex.split(spawn.call_args.args[0])
    assert argv[0].endswith("v2/bin/codeteam2")
    assert argv[1:] == ["say", str(actual_team.manifest), "general", "codeteam", "--fresh", "REQUEST", "Kong", "two words"]


@pytest.mark.parametrize("kwargs", [{"fresh": False}, {}], ids=["explicit-false", "default"])
def test_default_notify_unmarked_argv(actual_team, monkeypatch, kwargs):
    spawn = Mock()
    monkeypatch.setattr(cl, "spawn", spawn)
    actual_team.notify("Kong", "REQUEST", "two words", **kwargs)
    argv = shlex.split(spawn.call_args.args[0])
    assert argv[0].endswith("v2/bin/codeteam2")
    assert argv[1:] == ["say", str(actual_team.manifest), "general", "codeteam", "REQUEST", "Kong", "two words"]


@pytest.mark.parametrize(("fresh", "expected"), [
    (True, ["echo", "--fresh", "REQUEST", "Kong", "two words"]),
    (False, ["echo", "REQUEST", "Kong", "two words"]),
], ids=["marked", "unmarked"])
def test_custom_notify_template(actual_team, monkeypatch, fresh, expected):
    actual_team.cfg = {"notify": "echo {fresh} {kind} {to} {text}"}
    spawn = Mock()
    monkeypatch.setattr(cl, "spawn", spawn)
    actual_team.notify("Kong", "REQUEST", "two words", fresh=fresh)
    assert shlex.split(spawn.call_args.args[0]) == expected


def test_legacy_custom_notify_template_remains_unmarked(actual_team, monkeypatch):
    actual_team.cfg = {"notify": "echo {kind} {to} {text}"}
    spawn = Mock()
    monkeypatch.setattr(cl, "spawn", spawn)
    actual_team.notify("Kong", "REQUEST", "two words", fresh=True)
    assert shlex.split(spawn.call_args.args[0]) == ["echo", "REQUEST", "Kong", "two words"]


def test_stage3_request_names_each_features_findings(monkeypatch):
    team = SimpleNamespace(manifest="team.toml", repo=Path("repo"), landing="landing")
    rows = [
        {"wo": "wo-one", "zone": "cli", "feature": "feature-alpha", "tip": "tip-one", "seen": {}, "recipient": "Kong"},
        {"wo": "wo-two", "zone": "zone", "feature": "feature-beta", "tip": "tip-two", "seen": {}, "recipient": "Kong"},
    ]
    monkeypatch.setattr(cl, "landed_refs", lambda team, repo: ["refs/heads/landing"])
    text = cl.stage3_request(team, rows)
    assert "; your earlier findings on feature feature-alpha: codeteam-land team.toml findings feature-alpha" in text
    assert "; your earlier findings on feature feature-beta: codeteam-land team.toml findings feature-beta" in text
    assert "verdict" not in text


@pytest.fixture
def owner_messages(tmp_path, monkeypatch):
    team = SimpleNamespace(manifest="team.toml", repo=tmp_path / "repo", dir=tmp_path, notify=Mock())
    monkeypatch.setattr(cl, "owners", lambda team: ["Kong", "Nagatha"])
    started = [({"feature": "alpha", "landed": [
        {"wo": "wo-earlier", "zone": "cli", "hash": "earlier"},
    ]}, {"n": 2}, [
        {"wo": "wo-current", "zone": "cli", "hash": "abc123"},
        {"wo": "wo-other-current", "zone": "zone", "hash": "def456"},
    ])]
    cl.notify_owners(team, started)
    return team.notify.call_args_list


def test_owner_review_requests_are_fresh(owner_messages):
    assert [call.args[0] for call in owner_messages] == ["Kong", "Nagatha"]
    assert all(call.kwargs == {"fresh": True} for call in owner_messages)


def test_nagatha_review_request_names_queue(owner_messages):
    nagatha = next(call for call in owner_messages if call.args[0] == "Nagatha")
    assert "codeteam-land team.toml queue" in nagatha.args[2]


def test_owner_review_requests_name_only_current_batch(owner_messages):
    assert len(owner_messages) == 2
    for call in owner_messages:
        assert "wo-current" in call.args[2]
        assert "wo-other-current" in call.args[2]
        assert "wo-earlier" not in call.args[2]


def test_send_review_back_is_not_fresh(monkeypatch):
    team = SimpleNamespace(wo=Mock(return_value={"wo": "wo-one", "queued": "now"}),
                           save_wo=Mock(), notify=Mock(), log=Mock())
    monkeypatch.setattr(cl, "entry_path", lambda team, wo: None)
    cl.send_review_back(team, {"wo": "wo-one", "zone": "cli"},
                        [{"id": "f#1", "where": "a.py:1", "what": "broken"}], "Kong")
    team.notify.assert_called_once()
    assert team.notify.call_args.args[0:2] == ("Coord-cli", "REQUEST")
    assert team.notify.call_args.kwargs.get("fresh", False) is False


def test_notify_finding_is_not_fresh():
    team = SimpleNamespace(c=lambda key, default: default, m={}, manifest="team.toml", notify=Mock())
    finding = SimpleNamespace(zone="cli", kind="code", wo=["wo-one"], severity=2,
                              where="a.py:1", what="broken", belongs=None)
    cl.notify_finding(team, finding, "f#1", "Kong")
    team.notify.assert_called_once()
    assert team.notify.call_args.args[0:2] == ("Coord-cli", "REQUEST")
    assert team.notify.call_args.kwargs.get("fresh", False) is False


def test_move_backlog_is_not_fresh(tmp_path, monkeypatch):
    (tmp_path / "reviews").mkdir()
    team = SimpleNamespace(repo=tmp_path, dir=tmp_path, zones={"cli": ["bin"]},
                           manifest="team.toml", m={}, c=lambda key, default: default, notify=Mock())
    monkeypatch.setattr(cl, "out", lambda *args: "bin/example.py")
    cl.move_backlog(team, "base", "old")
    team.notify.assert_called_once()
    assert team.notify.call_args.args[0:2] == ("Kong", "REQUEST")
    assert team.notify.call_args.kwargs.get("fresh", False) is False


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
