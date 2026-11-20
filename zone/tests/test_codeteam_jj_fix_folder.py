"""Unit contracts for cutting a sparse fix workspace."""
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


ROOT = Path(__file__).resolve().parents[2]
CHANGE = "ytqvnlltkqmxrxyzwyknqvltkmxryzqw"
COMMIT = "a" * 40


class JjError(Exception):
    pass


@pytest.fixture
def unit(tmp_path):
    spec = importlib.util.spec_from_file_location("fix_folder_unit", ROOT / "share/codeteam_jj_fix_folder.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    host = SimpleNamespace(current_commit=Mock(return_value=(CHANGE, "b" * 40)), _add_folder=Mock(),
                           _log=Mock(return_value=COMMIT + "\n"), JjError=JjError,
                           _LIST_COMMITS='commit_id ++ "\\n"')
    module.host = host
    return SimpleNamespace(module=module, host=host, repo=tmp_path / "repo", parent=tmp_path / "guard",
                           config=object(), run=object(), lock=object(), paths=["zone/src", "Makefile"])


def call(unit, revision="bbbbbbbb", paths=None):
    return unit.module.fix_folder(unit.repo, unit.parent, revision, unit.paths if paths is None else paths,
                                  config=unit.config, run=unit.run, lock=unit.lock)


def test_current_commit_refusal_propagates_without_add(unit):
    unit.host.current_commit.side_effect = ValueError("bad revision")
    with pytest.raises(ValueError, match="bad revision"):
        call(unit)
    unit.host._add_folder.assert_not_called()

