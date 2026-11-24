"""ZITs: fix_folder's check for an existing fix folder, on real guard folders in tmp_path; its jj host calls are
stubbed."""
import importlib.util
import os
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)
ROOT = Path(__file__).resolve().parents[3]
CHANGE = "ytqvnlltkqmxrxyzwyknqvltkmxryzqw"
COMMIT = "a" * 40
NAME = "fix-ytqvnlltkqmx"


class JjError(Exception):
    pass


@pytest.fixture
def unit(tmp_path):
    spec = importlib.util.spec_from_file_location("fix_folder_unit", ROOT / "share/codeteam_jj_fix_folder.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    host = SimpleNamespace(current_commit=Mock(return_value=(CHANGE, "b" * 40)), _add_folder=Mock(),
                           _log=Mock(return_value=COMMIT + "\n"), JjError=JjError,
                           _LIST_COMMITS='commit_id ++ "\\n"', history=Mock(return_value="jj"))
    module.host = host
    return SimpleNamespace(module=module, host=host, repo=tmp_path / "repo", parent=tmp_path / "guard",
                           config=object(), run=object(), lock=object(), paths=["zone/src", "Makefile"])


def call(unit, revision="bbbbbbbb", paths=None):
    return unit.module.fix_folder(unit.repo, unit.parent, revision, unit.paths if paths is None else paths,
                                  config=unit.config, run=unit.run, lock=unit.lock)


def test_existing_folder_is_refused_without_add(unit):
    folder = unit.parent / NAME
    folder.mkdir(parents=True)
    with pytest.raises(JjError) as caught:
        call(unit)
    assert str(folder) in str(caught.value)
    unit.host._add_folder.assert_not_called()


def test_adds_sparse_folder_on_full_change_and_returns_new_parent(unit):
    assert call(unit) == (CHANGE, COMMIT, unit.parent / NAME, NAME)
    unit.host.current_commit.assert_called_once_with(unit.repo, "bbbbbbbb", config=unit.config, run=unit.run)
    unit.host._add_folder.assert_called_once_with(unit.repo, unit.repo, unit.parent / NAME, NAME,
                                                  f"change_id({CHANGE})", unit.paths,
                                                  unit.config, unit.run, unit.lock)
    unit.host._log.assert_called_once_with(unit.parent / NAME, "@-", unit.host._LIST_COMMITS,
                                           unit.config, unit.run)


def test_empty_paths_add_error_propagates(unit):
    unit.host._add_folder.side_effect = ValueError("a folder needs at least one sparse path")
    with pytest.raises(ValueError, match="sparse path"):
        call(unit, paths=[])
    assert unit.host._add_folder.call_args.args[5] == []
    unit.host._log.assert_not_called()
