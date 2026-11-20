"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import pytest

loader = importlib.machinery.SourceFileLoader('cl_history', str(Path(__file__).resolve().parents[2] / 'bin/codeteam-land'))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=0)):
    loader.exec_module(cl)


def test_history_ignores_skips_and_explicit_load():
    rows = [
        {'commit': 'old', 'result': 'pass', 'tests': [{'name': 'a', 'result': 'pass'}]},
        {'commit': 'failure', 'result': 'fail', 'tests': [{'name': 'a', 'result': 'load'}]},
        {'commit': 'skip', 'result': 'pass', 'skipped': True, 'tests': []},
    ]
    assert cl.load_history(rows, 'a') == 'old'


def test_history_unlisted_test_in_passing_run():
    assert cl.load_history([{'commit': 'p', 'result': 'pass', 'tests': []}], 'a') == 'p'


def test_history_ignores_nonvalidation_results():
    assert cl.load_history([{'commit': 'p', 'result': 'error', 'tests': [{'name': 'a', 'result': 'pass'}]}], 'a') is None


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
