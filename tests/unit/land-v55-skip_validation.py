"""SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
import pytest

loader = importlib.machinery.SourceFileLoader('cl_skip', str(Path(__file__).resolve().parents[2] / 'bin/codeteam-land'))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize('v55', [False, True])
@pytest.mark.parametrize('lab', [False, True])
def test_skip_writes_pass_and_log_without_notification(tmp_path, v55, lab):
    team = SimpleNamespace(dir=tmp_path, v55=v55, lab=lab, notify=Mock())
    with patch.object(cl, 'now', return_value='now'):
        row = cl.skip_validation(team, 'C', 'P')
    expected = {'time': 'now', 'commit': 'C', 'result': 'pass', 'seconds': 0, 'tests': [], 'skipped': True, 'last_pass': 'P'}
    if not lab:
        expected['v54'] = True
    assert row == expected
    assert json.loads((tmp_path / 'validation-results.jsonl').read_text()) == expected
    log = json.loads((tmp_path / 'load-failures.jsonl').read_text())
    assert (log['kind'], log['rule'], log['commit'], log['last_pass']) == ('skipped run', 5, 'C', 'P')
    assert 'SPEC v5.5 Stage 7 step 1, creator #7311' in log['reason']
    team.notify.assert_not_called()


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
