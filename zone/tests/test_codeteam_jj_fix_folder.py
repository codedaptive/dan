"""Unit contracts for cutting a fix folder."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


CHANGE = "ytqvnlltkqmxrxyzwyknqvltkmxryzqw"


class JjError(Exception):
    pass


@pytest.fixture
def unit(tmp_path, load_share):
    host = SimpleNamespace(current_commit=Mock(return_value=(CHANGE, "b" * 40)), _squash_by_change=Mock(),
                           add_request_folder=Mock(), _git=Mock(), JjError=JjError)
    module = load_share("codeteam_jj_fix_folder.py", host)
    return SimpleNamespace(module=module, host=host, repo=tmp_path / "repo", parent=tmp_path / "guard",
                           config=object(), run=object(), lock=object(), paths=["zone/src", "Makefile"])


def call(unit, revision="bbbbbbbb", paths=None):
    return unit.module.fix_folder(unit.repo, unit.parent, revision, unit.paths if paths is None else paths,
                                  config=unit.config, run=unit.run, lock=unit.lock)


def test_current_commit_refusal_propagates_without_add(unit):
    unit.host.current_commit.side_effect = ValueError("bad revision")
    with pytest.raises(ValueError, match="bad revision"):
        call(unit)
    unit.host._squash_by_change.assert_not_called()
    unit.host.add_request_folder.assert_not_called()
