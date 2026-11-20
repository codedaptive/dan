"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import pytest

loader = importlib.machinery.SourceFileLoader('cl_rerun', str(Path(__file__).resolve().parents[2] / 'bin/codeteam-land'))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize('v55', [False, True])
def test_steps_rerun_alone_uses_dedicated_log(v55):
    team = SimpleNamespace(v55=v55)
    tier = {'steps': True, 'suite': 'validate-suite'}
    with patch.object(cl, 'check_at', return_value={'result': 'pass'}) as check:
        assert cl.rerun_alone(team, tier, 'abcdef', 'a test') == 'pass'
    check.assert_called_once_with(team, tier, 'abcdef', 'validation', suite="validate-suite --only 'a test'", log='abcdef.rerun-9939b05d')


@pytest.mark.parametrize('v55', [False, True])
@pytest.mark.parametrize('result', ['fail', 'hung'])
def test_failed_or_hung_rerun_is_returned(v55, result):
    team = SimpleNamespace(v55=v55)
    with patch.object(cl, 'check_at', return_value={'result': result}):
        assert cl.rerun_alone(team, {'steps': True, 'suite': 'validate-suite'}, 'abcdef', 'a test') == result


@pytest.mark.parametrize('v55', [False, True])
def test_template_and_unrunnable_tiers(v55):
    team = SimpleNamespace(v55=v55)
    tier = {'rerun': 'make one TEST={test}'}
    with patch.object(cl, 'check_at', return_value={'result': 'toolchain'}) as check:
        assert cl.rerun_alone(team, tier, 'abcdef', 'a test') is None
        assert check.call_args.kwargs['suite'] == "make one TEST='a test'"
        check.reset_mock()
        assert cl.rerun_alone(team, {}, 'abcdef', 'a test') is None
        check.assert_not_called()


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
