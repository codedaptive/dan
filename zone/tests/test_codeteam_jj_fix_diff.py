import importlib.machinery
import importlib.util
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def fix_diff():
    name = "codeteam_jj_fix_diff_unit_under_test"
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "share" / "codeteam_jj_fix_diff.py"))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    module.host = SimpleNamespace(require_version=Mock(), _jj=Mock(return_value=SimpleNamespace(stdout="diff\n \n")))
    return module


@pytest.mark.parametrize("explicit_run", [True, False], ids=["explicit-run", "default-run"])
def test_fix_diff_calls_jj_and_returns_stdout_unchanged(fix_diff, explicit_run):
    folder, config, run = object(), object(), object()
    kwargs = {"config": config}
    if explicit_run:
        kwargs["run"] = run
    assert fix_diff.fix_diff(folder, "R", "F", **kwargs) == "diff\n \n"
    actual_run = run if explicit_run else None
    fix_diff.host.require_version.assert_called_once_with(folder, config=config, run=actual_run)
    fix_diff.host._jj.assert_called_once_with(["diff", "--from", "R", "--to", "F"], folder, config, actual_run)


@pytest.mark.parametrize("reviewed,fix", [("", "F"), ("R", "")], ids=["empty-reviewed", "empty-fix"])
def test_fix_diff_rejects_empty_revision(fix_diff, reviewed, fix):
    with pytest.raises(ValueError):
        fix_diff.fix_diff("folder", reviewed, fix, config="cfg")
    fix_diff.host._jj.assert_not_called()
