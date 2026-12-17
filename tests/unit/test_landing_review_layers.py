# codechi:test zut
"""Layer command selects the correct source and labels its results."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.review import layers
from dan.testing.landing_jobs import isolate


@pytest.fixture
def ports():
    return SimpleNamespace(git=Mock(side_effect=AssertionError("unexpected git")),
                           out=Mock(side_effect=AssertionError("unexpected out")))


@pytest.fixture
def team():
    return SimpleNamespace(v55=True, landing="landing", integration="integration",
                           repo=Path("repo"), manifest="team.toml", m={})


@pytest.fixture
def layer_fakes(monkeypatch):
    probe = Mock(return_value=(["a", "b"], []))
    monkeypatch.setattr(layers, "layer_violations", probe)
    return probe


def test_change_wins_over_ref_and_feature(ports, monkeypatch, capsys):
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

    monkeypatch.setattr(layers, "layer_violations", unexpected_layers)
    monkeypatch.setattr(layers, "feature_layer_changes", unexpected_feature)
    change = Mock(return_value=(["a", "b"], "commit123", "change label", []))
    monkeypatch.setattr("dan.landing.review.change_layers.change_layer_changes", change)
    with pytest.raises(SystemExit) as exc:
        layers.cmd_layers(team, SimpleNamespace(ref="other-ref", feature="F", change="X", json=False), ports=ports)
    assert exc.value.code == 0
    change.assert_called_once_with(ports, team, "X")
    assert capsys.readouterr().out == "layers: 0 violations at change label (order: a < b)\n"


@pytest.mark.parametrize("v55, ref, selected, output", [
    pytest.param(True, None, "integration", "layers: 0 violations at integration (order: a < b)\n", id="v55-integration"),
    pytest.param(True, "chosen-ref", "chosen-ref", "layers: 0 violations at chosen-ref (order: a < b)\n", id="explicit"),
    pytest.param(False, None, "landing", "layers: 0 violations at landing (order: a < b)\n", id="v54-landing"),
])
def test_layers_selects_ref(ports, team, layer_fakes, capsys, v55, ref, selected, output):
    team.v55 = v55
    with pytest.raises(SystemExit) as exc:
        layers.cmd_layers(team, SimpleNamespace(ref=ref, feature=None, change=None, json=False), ports=ports)
    assert exc.value.code == 0
    layer_fakes.assert_called_once_with(team, selected, ports=ports)
    assert capsys.readouterr().out == output


def test_change_without_order_reports_commit_and_returns(ports, team, monkeypatch, capsys):
    monkeypatch.setattr("dan.landing.review.change_layers.change_layer_changes", Mock(return_value=([], "commit123", "label", [])))
    monkeypatch.setattr(layers, "layer_violations", Mock(side_effect=AssertionError("unexpected layer_violations")))

    assert layers.cmd_layers(team, SimpleNamespace(ref=None, feature=None, change="X", json=False), ports=ports) is None
    assert capsys.readouterr().out == "no [layers] order in team.toml at commit123: nothing to check\n"


def test_without_change_and_order_keeps_existing_message(ports, team, monkeypatch, capsys):
    monkeypatch.setattr(layers, "layer_violations", Mock(return_value=([], [])))

    assert layers.cmd_layers(team, SimpleNamespace(ref=None, feature=None, change=None, json=False), ports=ports) is None
    assert capsys.readouterr().out == "no [layers] order in team.toml: nothing to check\n"


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, layers, 'git', 'out')
