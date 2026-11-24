"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import pytest

loader = importlib.machinery.SourceFileLoader('cl_changed', str(Path(__file__).resolve().parents[2] / 'bin/codeteam-land'))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize('v55', [False, True])
def test_changed_files_are_read_from_git_diff(v55):
    team = SimpleNamespace(repo=Path('/fake/repo'), v55=v55)
    with patch.object(cl, 'git', return_value=SimpleNamespace(returncode=0, stdout='a.py\ndocs/b.md\n')) as git:
        assert cl.changed_since(team, 'old', 'new') == ['a.py', 'docs/b.md']
        # --no-renames: a rename lists its old path too, so a product file renamed to a doc or test path, or a
        # validation test renamed out of its folder, still counts as changed (Kong check, finding 1).
        git.assert_called_once_with(team.repo, 'diff', '--name-only', '--no-renames', 'old', 'new', check=False)


@pytest.mark.parametrize('result', [SimpleNamespace(returncode=1, stdout='a.py'), SimpleNamespace(returncode=0, stdout=Mock())])
def test_failed_or_malformed_git_is_unknown(result):
    with patch.object(cl, 'git', return_value=result):
        assert cl.changed_since(SimpleNamespace(repo=Path('/fake/repo')), 'old', 'new') is None


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
