"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import pytest

loader = importlib.machinery.SourceFileLoader('cl_touches', str(Path(__file__).resolve().parents[2] / 'bin/codeteam-land'))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize('v55', [False, True])
def test_docs_do_not_touch(v55):
    team = SimpleNamespace(v55=v55, c=lambda key, default: default)
    assert cl.touches_test(team, '/tree', 'src/test.py', ['docs/x.md']) is False


@pytest.mark.parametrize('v55', [False, True])
def test_changed_test_itself_touches(v55):
    team = SimpleNamespace(v55=v55, c=lambda key, default: default)
    assert cl.touches_test(team, '/tree', 'tests/unit/a.py', ['tests/unit/a.py']) is True


@pytest.mark.parametrize('name,zone,reached,expected', [
    ('unit tests (tests/unit)', 'app', None, True),
    ('unit tests (tests/unit)', 'app', ['x'], True),
    ('unit tests (tests/unit)', 'app', [], False),
    ('validation tests (tests/validation)', 'orc', [], False),
])
def test_folder_reaching_tests(name, zone, reached, expected):
    team = SimpleNamespace(c=lambda key, default: default)
    with patch.object(cl, 'reaching_tests', return_value=reached), patch.object(cl, 'reach', return_value=[]), patch.object(cl, 'validation_zone', return_value=zone):
        assert cl.touches_test(team, '/tree', name, ['src/a.py']) is expected


@pytest.mark.parametrize('zone,reached,expected', [('app', ['app'], True), ('app', ['other'], False), ('orc', [], True)])
def test_zone_reach_and_orchestrator(zone, reached, expected):
    team = SimpleNamespace(c=lambda key, default: default)
    with patch.object(cl, 'validation_zone', return_value=zone), patch.object(cl, 'reach', return_value=reached):
        assert cl.touches_test(team, '/tree', 'case', ['src/a.py']) is expected


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
