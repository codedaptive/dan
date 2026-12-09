"""ZITs: fix_folder's check for an existing fix folder, on real guard folders in tmp_path; its host calls are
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
NAME = "fix-ytqvnlltkqmx"


class JjError(Exception):
    pass


@pytest.fixture
def unit(tmp_path):
    spec = importlib.util.spec_from_file_location("fix_folder_unit", ROOT / "share/codeteam_jj_fix_folder.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    host = SimpleNamespace(current_commit=Mock(return_value=(CHANGE, "b" * 40)), _squash_by_change=Mock(),
                           add_request_folder=Mock(), _git=Mock(), JjError=JjError)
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
    unit.host._squash_by_change.assert_not_called()
    unit.host.add_request_folder.assert_not_called()
