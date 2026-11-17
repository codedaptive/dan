"""Layer changes compare the published commit with its parent."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_change_layers", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_only_new_violations_are_reported(monkeypatch):
    team = SimpleNamespace()
    monkeypatch.setattr(cl, "published_change", Mock(return_value={"change_id": "fullchange", "commit": "commit123456"}), raising=False)
    old = {"from": "a", "to": "b", "manifest": "a/Cargo.toml:2"}
    moved = {"from": "a", "to": "b", "manifest": "a/Cargo.toml:9"}
    new = {"from": "a", "to": "c", "manifest": "a/Cargo.toml:3"}
    layers = Mock(side_effect=lambda team, ref: (["c", "b", "a"], [old]) if ref.endswith("^") else (["a", "b", "c"], [moved, new]))
    monkeypatch.setattr(cl, "layer_violations", layers)
    assert cl.change_layer_changes(team, "full") == (["a", "b", "c"], "commit123456", "commit123456 (new since commit1234^, change fullchange)", [new])
    assert [call.args[1] for call in layers.call_args_list] == ["commit123456", "commit123456^"]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
