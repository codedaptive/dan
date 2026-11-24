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

loader = importlib.machinery.SourceFileLoader('cl_fix_load', str(Path(__file__).resolve().parents[2] / 'bin/codeteam-land'))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize('v55', [False, True])
@pytest.mark.parametrize('zone,recipient', [('app', 'Coord-app'), ('orc', 'Skippy')])
def test_third_failure_requests_once_and_fourth_does_not(tmp_path, v55, zone, recipient):
    team = SimpleNamespace(dir=tmp_path, v55=v55, notify=Mock(), c=lambda key, default: 'Skippy' if key == 'orchestrator' else default)
    log = tmp_path / 'load-failures.jsonl'
    with patch.object(cl, 'validation_zone', return_value=zone):
        for count in range(1, 5):
            with log.open('a') as f:
                f.write(json.dumps({'kind': 'load failure', 'test': 'test A'}) + '\n')
            assert cl.load_fix_request(team, 'test A', 'abcdef012345', 'now') is (count == 3)
            assert team.notify.call_count == (0 if count < 3 else 1)
    assert team.notify.call_args.args[:2] == (recipient, 'REQUEST')
    text = team.notify.call_args.args[2]
    assert text.startswith(f'LOAD-FAILURE test A | zone {zone} |')
    assert 'wait on the event' in text
    requests = [json.loads(line) for line in log.read_text().splitlines() if json.loads(line)['kind'] == 'fix request']
    assert len(requests) == 1
    assert requests[0]['load_failures'] == 3


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
