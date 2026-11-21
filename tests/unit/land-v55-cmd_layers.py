"""Layer command selects the correct source and labels its results."""
import importlib.machinery
import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader(
    "cl_cmd_layers", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land")
)
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, {"SSH_AUTH_SOCK": "/tmp/agent.sock"}), patch.object(
    subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)
):
    loader.exec_module(cl)


@pytest.fixture
def team():
    return SimpleNamespace(v55=True, landing="landing", integration="integration",
                           repo=Path("repo"), manifest="team.toml", m={})


@pytest.fixture
def layer_fakes(monkeypatch):
    layers = Mock(return_value=(["a", "b"], []))
    monkeypatch.setattr(cl, "layer_violations", layers)
    monkeypatch.setattr(cl, "git", Mock(side_effect=AssertionError("unexpected git")))
    monkeypatch.setattr(cl, "out", Mock(side_effect=AssertionError("unexpected out")))
    return layers


def test_change_uses_its_order_and_label_without_reading_landing(team, monkeypatch, capsys):
    def unexpected_layers(*args):
        pytest.fail("--change must not call layer_violations directly")

    monkeypatch.setattr(cl, "layer_violations", unexpected_layers)
    change = Mock(return_value=(["a", "b"], "commit123", "change label", []))
    monkeypatch.setattr(cl, "change_layer_changes", change)
    with pytest.raises(SystemExit) as exc:
        cl.cmd_layers(team, SimpleNamespace(ref=None, feature=None, change="X", json=False))
    assert exc.value.code == 0
    change.assert_called_once_with(team, "X")
    assert capsys.readouterr().out == "layers: 0 violations at change label (order: a < b)\n"


def test_change_wins_over_ref_and_feature(monkeypatch, capsys):
    class Team:
        v55 = True
        integration = "integration"
        repo = Path("repo")
        manifest = "team.toml"

        @property
        def landing(self):
            pytest.fail("--change must not read the landing ref")

    team = Team()

    def unexpected_layers(*args):
        pytest.fail("--change must not call layer_violations directly")

    def unexpected_feature(*args):
        pytest.fail("--change must not call feature_layer_changes")

    monkeypatch.setattr(cl, "layer_violations", unexpected_layers)
    monkeypatch.setattr(cl, "feature_layer_changes", unexpected_feature)
    change = Mock(return_value=(["a", "b"], "commit123", "change label", []))
    monkeypatch.setattr(cl, "change_layer_changes", change)
    with pytest.raises(SystemExit) as exc:
        cl.cmd_layers(team, SimpleNamespace(ref="other-ref", feature="F", change="X", json=False))
    assert exc.value.code == 0
    change.assert_called_once_with(team, "X")
    assert capsys.readouterr().out == "layers: 0 violations at change label (order: a < b)\n"


@pytest.mark.parametrize("v55, ref, selected, output", [
    pytest.param(True, None, "integration", "layers: 0 violations at integration (order: a < b)\n", id="v55-integration"),
    pytest.param(True, "chosen-ref", "chosen-ref", "layers: 0 violations at chosen-ref (order: a < b)\n", id="explicit"),
    pytest.param(False, None, "landing", "layers: 0 violations at landing (order: a < b)\n", id="v54-landing"),
])
def test_layers_selects_ref(team, layer_fakes, capsys, v55, ref, selected, output):
    team.v55 = v55
    with pytest.raises(SystemExit) as exc:
        cl.cmd_layers(team, SimpleNamespace(ref=ref, feature=None, change=None, json=False))
    assert exc.value.code == 0
    layer_fakes.assert_called_once_with(team, selected)
    assert capsys.readouterr().out == output


def test_change_without_order_reports_commit_and_returns(team, monkeypatch, capsys):
    monkeypatch.setattr(cl, "change_layer_changes", Mock(return_value=([], "commit123", "label", [])))
    monkeypatch.setattr(cl, "layer_violations", Mock(side_effect=AssertionError("unexpected layer_violations")))

    assert cl.cmd_layers(team, SimpleNamespace(ref=None, feature=None, change="X", json=False)) is None
    assert capsys.readouterr().out == "no [layers] order in team.toml at commit123: nothing to check\n"


def test_without_change_and_order_keeps_existing_message(team, monkeypatch, capsys):
    monkeypatch.setattr(cl, "layer_violations", Mock(return_value=([], [])))

    assert cl.cmd_layers(team, SimpleNamespace(ref=None, feature=None, change=None, json=False)) is None
    assert capsys.readouterr().out == "no [layers] order in team.toml: nothing to check\n"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
