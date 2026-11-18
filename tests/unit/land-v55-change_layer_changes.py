"""Layer changes compare the published commit with its parent."""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_change_layers", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, {"SSH_AUTH_SOCK": "/tmp/agent.sock"}), patch.object(
    subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)
):
    loader.exec_module(cl)


def test_only_new_violations_are_reported(monkeypatch):
    team = SimpleNamespace()
    monkeypatch.setattr(cl, "published_change", Mock(return_value={"change_id": "fullchange", "commit": "commit123456"}), raising=False)
    old = {"from": "a", "to": "b", "manifest": "a/Cargo.toml:2"}
    moved = {"from": "a", "to": "b", "manifest": "a/Cargo.toml:9"}
    new = {"from": "a", "to": "c", "manifest": "a/Cargo.toml:3"}
    monkeypatch.setattr(cl, "manifest_at", Mock(return_value={}), raising=False)
    layers = Mock(side_effect=lambda team, ref, m=None: (["c", "b", "a"], [old]) if ref.endswith("^") else (["a", "b", "c"], [moved, new]))
    monkeypatch.setattr(cl, "layer_violations", layers)
    assert cl.change_layer_changes(team, "full") == (["a", "b", "c"], "commit123456", "commit123456 (new since commit1234^, change fullchange)", [new])
    assert [c.args[1] for c in layers.call_args_list] == ["commit123456", "commit123456^"]


def test_each_side_uses_its_own_manifest_and_commit_order(monkeypatch):
    team = SimpleNamespace()
    monkeypatch.setattr(cl, "published_change", Mock(return_value={"change_id": "ch", "commit": "c1"}))
    manifests = Mock(side_effect=lambda team, ref: {"at": ref})
    layers = Mock(side_effect=[(["commit"], []), (["parent"], [])])
    monkeypatch.setattr(cl, "manifest_at", manifests)
    monkeypatch.setattr(cl, "layer_violations", layers)

    assert cl.change_layer_changes(team, "full") == (
        ["commit"], "c1", "c1 (new since c1^, change ch)", [],
    )
    assert manifests.call_args_list == [call(team, "c1"), call(team, "c1^")]
    assert layers.call_args_list == [
        call(team, "c1", {"at": "c1"}),
        call(team, "c1^", {"at": "c1^"}),
    ]


def test_no_parent_violations_makes_all_commit_violations_new(monkeypatch):
    team = SimpleNamespace()
    monkeypatch.setattr(cl, "published_change", Mock(return_value={"change_id": "ch", "commit": "c1"}))
    monkeypatch.setattr(cl, "manifest_at", Mock(return_value={}))
    monkeypatch.setattr(cl, "layer_violations", Mock(side_effect=[
        (["libs", "apps"], [
            {"from": "libs/a", "to": "apps/b", "manifest": "libs/a/Cargo.toml:2"},
            {"from": "libs/c", "to": "apps/d", "manifest": "libs/c/Cargo.toml:4"},
        ]),
        ([], []),
    ]))

    assert cl.change_layer_changes(team, "full") == (
        ["libs", "apps"], "c1", "c1 (new since c1^, change ch)",
        [
            {"from": "libs/a", "to": "apps/b", "manifest": "libs/a/Cargo.toml:2"},
            {"from": "libs/c", "to": "apps/d", "manifest": "libs/c/Cargo.toml:4"},
        ],
    )


def test_unpublished_change_dies_before_reading_manifests(monkeypatch):
    class DieCalled(Exception):
        pass

    team = SimpleNamespace()
    published = Mock(return_value=None)
    die = Mock(side_effect=DieCalled)
    manifests = Mock()
    layers = Mock()
    monkeypatch.setattr(cl, "published_change", published)
    monkeypatch.setattr(cl, "die", die)
    monkeypatch.setattr(cl, "manifest_at", manifests)
    monkeypatch.setattr(cl, "layer_violations", layers)

    with pytest.raises(DieCalled):
        cl.change_layer_changes(team, "full")

    published.assert_called_once_with(team, "full")
    die.assert_called_once_with("full: not a published change")
    manifests.assert_not_called()
    layers.assert_not_called()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
