"""Under [land] v55 validation targets the base tip and promotion is refused; with v55 off, both still reach Stage 7."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_promote", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def landing(tmp_path, monkeypatch):
    monkeypatch.setattr(cl, "git", Mock(side_effect=AssertionError("unexpected git call")))
    monkeypatch.setattr(cl, "out", Mock(side_effect=AssertionError("unexpected out call")))
    return SimpleNamespace(team=SimpleNamespace(v55=True, dir=tmp_path, repo=tmp_path, m={}))


def test_switch_off_validation_still_promotes(landing, monkeypatch):
    landing.team.v55 = False
    stage = Mock()
    monkeypatch.setattr(cl, "stage7", stage)
    cl.promote_validated(landing.team, "commit", {"commit": "commit", "result": "pass", "tests": []})
    stage.assert_called_once_with(landing.team, "commit")


def test_switch_off_manual_promote_still_calls_stage7(landing, monkeypatch):
    landing.team.v55 = False
    monkeypatch.setattr(cl, "v54_unmoved", lambda team: False)
    stage = Mock(return_value="commit")
    monkeypatch.setattr(cl, "stage7", stage)
    assert cl.cmd_promote(landing.team, SimpleNamespace(hash="commit")) == "commit"
    stage.assert_called_once_with(landing.team, "commit")


def test_v55_validation_does_not_promote(landing, monkeypatch):
    stage = Mock()
    monkeypatch.setattr(cl, "stage7", stage)
    cl.promote_validated(landing.team, "commit", {"commit": "commit", "result": "pass", "tests": []})
    stage.assert_not_called()


def test_v55_manual_promote_refuses(landing, monkeypatch, capsys):
    monkeypatch.setattr(cl, "v54_unmoved", lambda team: False)
    monkeypatch.setattr(cl, "stage7", Mock(return_value="commit"))
    with pytest.raises(SystemExit) as exc:
        cl.cmd_promote(landing.team, SimpleNamespace(hash="commit"))
    assert exc.value.code == 5
    assert capsys.readouterr() == ("", "promote is not used under [land] v55: the base moves at publish (G8)\n")


def test_v55_validation_targets_base_tip(landing, monkeypatch):
    monkeypatch.setattr(cl, "out", lambda repo, *args: "basetip" if args == ("rev-parse", "main") else "landingtip\n")
    assert cl.stage6_target(landing.team) == "basetip"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
