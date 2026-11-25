"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import pytest

loader = importlib.machinery.SourceFileLoader('cl_unchanged', str(Path(__file__).resolve().parents[2] / 'bin/codeteam-land'))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize('v55', [False, True])
@pytest.mark.parametrize('files,expected', [([], 'P'), (['docs/a.md', 'tests/unit/a.py'], 'P'), (['src/a.py'], None), (['tests/validation/a.py'], None), (None, None)])
def test_file_classification(v55, files, expected):
    team = SimpleNamespace(v55=v55, c=lambda key, default: default)
    rows = [{'commit': 'P', 'result': 'pass', 'tests': []}]
    with patch.object(cl, 'changed_since', return_value=files, create=True), \
         patch.object(cl, 'folder_kind', side_effect=lambda p: 'validation' if str(p).startswith('tests/validation/') else 'unit', create=True):
        assert cl.unchanged_since_pass(team, rows, 'C') == expected


def test_no_passing_history_runs():
    team = SimpleNamespace(c=lambda key, default: default)
    assert cl.unchanged_since_pass(team, [], 'C') is None


def test_last_pass_is_the_newest_passing_run():
    # F, the newest run, failed: the last pass is P, and P..C has product code, so C runs.
    team = SimpleNamespace(c=lambda key, default: default)
    rows = [{'commit': 'P', 'result': 'pass', 'tests': []}, {'commit': 'F', 'result': 'fail', 'tests': []}]
    changed = {'P': ['app/x.py'], 'F': ['README.md']}
    with patch.object(cl, 'changed_since', side_effect=lambda team, base, C: changed[base], create=True):
        assert cl.unchanged_since_pass(team, rows, 'C') is None


def test_validation_folder_outside_default_path_runs():
    team = SimpleNamespace(c=lambda key, default: default)
    rows = [{'commit': 'P', 'result': 'pass', 'tests': []}]
    with patch.object(cl, 'changed_since', return_value=['packages/foo/validation/test_a.py'], create=True), \
         patch.object(cl, 'folder_kind', return_value='validation', create=True):
        assert cl.unchanged_since_pass(team, rows, 'C') is None


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
