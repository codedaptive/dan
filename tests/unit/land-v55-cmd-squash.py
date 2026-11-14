"""Unit contracts for message handling in the squash command."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_cmd_squash", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", side_effect=AssertionError("unexpected subprocess")):
    loader.exec_module(cl)


@pytest.fixture
def unit(monkeypatch):
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    made = SimpleNamespace(change_id="change", commit_id="commit", conflicted=False)
    fake = SimpleNamespace(zit_lock=Mock(return_value=nullcontext()),
                           squash_out=Mock(return_value="existing-change"),
                           rework=Mock(return_value=made), squash=Mock(return_value=made))
    config = object()
    monkeypatch.setattr(cl, "codeteam_jj", fake)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "existing_zone_folder", Mock(return_value=Path("/no/such/folder")))
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=config))
    monkeypatch.setattr(cl, "jj_failures", Mock(return_value=nullcontext()))
    return SimpleNamespace(fake=fake, config=config,
                           team=SimpleNamespace(repo=Path("/no/such/repo"), m={"base": "main"}),
                           args=SimpleNamespace(zone="app", message=None))


def test_rework_passes_nonempty_message(unit, capsys):
    unit.args.message = "relabel wo-x"
    cl.cmd_squash(unit.team, unit.args)
    unit.fake.squash.assert_not_called()
    assert capsys.readouterr().out == "rework change commit\n"
    unit.fake.rework.assert_called_once()
    args, kwargs = unit.fake.rework.call_args
    assert args == (Path("/no/such/repo"), Path("/no/such/folder"), "main", "zone/app")
    assert callable(kwargs.pop("lock"))
    assert kwargs == {"config": unit.config, "message": "relabel wo-x"}


def test_rework_omits_none_message(unit):
    unit.args.message = None
    cl.cmd_squash(unit.team, unit.args)
    unit.fake.rework.assert_called_once()
    assert "message" not in unit.fake.rework.call_args.kwargs
    unit.fake.squash.assert_not_called()


def test_rework_omits_empty_message(unit):
    unit.args.message = ""
    cl.cmd_squash(unit.team, unit.args)
    unit.fake.rework.assert_called_once()
    assert "message" not in unit.fake.rework.call_args.kwargs
    unit.fake.squash.assert_not_called()


def test_relabel_with_nothing_to_fold_still_reworks(unit):
    unit.args.message = "relabel"
    unit.fake.rework.return_value = SimpleNamespace(change_id="change", commit_id="commit", conflicted=False)
    cl.cmd_squash(unit.team, unit.args)
    unit.fake.rework.assert_called_once()
    unit.fake.squash.assert_not_called()


def test_first_squash_receives_message_positionally(unit):
    unit.fake.squash_out.return_value = None
    unit.args.message = "m"
    cl.cmd_squash(unit.team, unit.args)
    unit.fake.rework.assert_not_called()
    unit.fake.squash.assert_called_once()
    args, kwargs = unit.fake.squash.call_args
    assert args == (Path("/no/such/repo"), Path("/no/such/folder"), "main", "zone/app", "m")
    assert callable(kwargs.pop("lock"))
    assert kwargs == {"config": unit.config}


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
