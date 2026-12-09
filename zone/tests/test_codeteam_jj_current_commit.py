"""Unit contracts for resolving a change to its commit."""
import re
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


@pytest.fixture
def unit(tmp_path, load_share):
    module = load_share("codeteam_jj_current_commit.py", SimpleNamespace(
        _ccwuji_commit=Mock(), _CHANGE_ID=re.compile(r"[k-z]+")))
    return SimpleNamespace(module=module, host=module.host, repo=tmp_path / "repo", config=object(), run=object())


def resolve(unit, revision, **kwargs):
    return unit.module.current_commit(unit.repo, revision, config=unit.config, run=unit.run, **kwargs)


@pytest.mark.parametrize("revision", ["", "zone/cli", "ytq/0"])
def test_rejects_non_ids_without_a_call(unit, revision):
    with pytest.raises(ValueError):
        resolve(unit, revision)
    unit.host._ccwuji_commit.assert_not_called()
