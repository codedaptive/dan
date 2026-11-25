"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import pytest

loader = importlib.machinery.SourceFileLoader('cl_avg', str(Path(__file__).resolve().parents[2] / 'bin/codeteam-land'))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=0)):
    loader.exec_module(cl)


def test_local_one_minute_average():
    with patch.object(cl.os, 'getloadavg', return_value=(1.23, 1.1, 1.0)):
        assert cl.load_average({'local': True}) == 1.23


def test_remote_one_minute_average():
    tier = {'host': 'fake'}
    with patch.object(cl, 'ssh', return_value=SimpleNamespace(returncode=0, stdout='{ 1.23 1.10 1.00 }')) as ssh:
        assert cl.load_average(tier) == 1.23
    ssh.assert_called_once_with(tier, 'sysctl -n vm.loadavg', timeout=60)


def test_unavailable_average_is_none():
    with patch.object(cl.os, 'getloadavg', side_effect=OSError('unavailable')):
        assert cl.load_average({'local': True}) is None
    with patch.object(cl, 'ssh', return_value=SimpleNamespace(returncode=1, stdout='')):
        assert cl.load_average({'host': 'fake'}) is None


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
