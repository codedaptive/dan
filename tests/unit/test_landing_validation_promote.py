# codechi:test zit
"""Under [land] v55 validation targets the base tip and promotion is refused; with v55 off, both still reach Stage 7."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.validation import promotion, runner, target
from dan.testing.landing_jobs import isolate
from dan.testing.validation import validation_inputs


@pytest.fixture
def landing():
    ports = validation_inputs(git=Mock(side_effect=AssertionError("unexpected git call")),
                              out=Mock(side_effect=AssertionError("unexpected out call")))
    return SimpleNamespace(ports=ports, team=SimpleNamespace(v55=True, dir=ports.root, repo=ports.root, m={}))


@pytest.mark.parametrize("v55", [False, True], ids=["v54-promotes", "v55-does-not-promote"])
def test_validation_promotion(landing, monkeypatch, v55):
    landing.team.v55 = v55
    stage = Mock()
    monkeypatch.setattr(runner, "stage7", stage)
    runner.promote_validated(landing.ports, landing.team, "commit", {"commit": "commit", "result": "pass", "tests": []})
    if v55:
        stage.assert_not_called()
    else:
        stage.assert_called_once_with(landing.ports, landing.team, "commit")


@pytest.mark.parametrize(
    "v55,requested,full",
    [
        pytest.param(False, "def5a149", "def5a149130f0000000000000000000000000000", id="v54-promotes"),
        pytest.param(False, "@", "", id="v54-not-a-commit-refuses"),
        pytest.param(True, "def5a149", "def5a149130f0000000000000000000000000000", id="v55-refuses"),
    ],
)
def test_manual_promote(landing, monkeypatch, capsys, v55, requested, full):
    landing.team.v55 = v55
    landing.ports.v54_unmoved = lambda team: False
    commit_of = Mock(return_value=full)
    landing.ports.commit_of = commit_of
    stage = Mock(return_value="commit")
    monkeypatch.setattr(promotion, "stage7", stage)
    if not v55 and not full:
        with pytest.raises(SystemExit) as exc:
            promotion.cmd_promote(landing.ports, landing.team, SimpleNamespace(hash=requested))
        assert exc.value.code == 5
        assert capsys.readouterr() == ("", "@ is not a commit\n")
        commit_of.assert_called_once_with(landing.team.repo, requested)
        stage.assert_not_called()
    elif not v55:
        assert promotion.cmd_promote(landing.ports, landing.team, SimpleNamespace(hash=requested)) == "commit"
        commit_of.assert_called_once_with(landing.team.repo, requested)
        stage.assert_called_once_with(landing.ports, landing.team, full)
    else:
        with pytest.raises(SystemExit) as exc:
            promotion.cmd_promote(landing.ports, landing.team, SimpleNamespace(hash=requested))
        assert exc.value.code == 5
        assert capsys.readouterr() == ("", "promote is not used under [land] v55: the base moves at publish (G8)\n")
        commit_of.assert_not_called()
        stage.assert_not_called()


def test_v55_validation_targets_base_tip(landing, monkeypatch):
    monkeypatch.setattr(landing.ports, "out", lambda repo, *args: "basetip" if args == ("rev-parse", "main") else "landingtip\n")
    assert target.stage6_target(landing.ports, landing.team) == "basetip"


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, promotion, 'git', 'out', 'reach', 'v54_unmoved')
    isolate(monkeypatch, target, 'git', 'out')
