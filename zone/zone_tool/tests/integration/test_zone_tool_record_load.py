"""Record the machine load across a test run and its hang-watch polls."""

import json
import os
import subprocess
from types import SimpleNamespace

import pytest

from zone_tool.record_path import record_path


@pytest.mark.parametrize('loads,expected_start,expected_end,expected_mean', [
    ((1.0, 9.0, 5.0, 3.14), 1.0, 3.1, 4.5),
])
def test_cmd_test_record_load(zt, tmp_path, monkeypatch, patch_zt, loads, expected_start, expected_end, expected_mean):
    readings = iter(loads)
    monkeypatch.setattr(os, 'getloadavg', lambda: (value := next(readings), value, value))
    patch_zt('top', lambda: tmp_path)
    patch_zt('record_hit', lambda *args: (None, ('tree', []), 'hash', None, None))
    patch_zt('commit_state', lambda root: (None, False))
    patch_zt('append_commit_record', lambda *args: None)

    timeouts = iter((True, True, False))

    def wait(timeout=None):
        if next(timeouts):
            raise subprocess.TimeoutExpired('fake-test', timeout)
        return 0

    monkeypatch.setattr(zt.subprocess, 'Popen', lambda *args, **kwargs: SimpleNamespace(stdout=[], pid=123, wait=wait))
    monkeypatch.setattr(zt.subprocess, 'run', lambda *args, **kwargs: SimpleNamespace(stdout=''))
    zt.cmd_test(['--key', 'key', '--', 'fake-test'])
    record = json.loads(record_path(tmp_path, 'key').read_text())
    assert record['load_at_start'] == expected_start
    assert record['load_at_end'] == expected_end
    assert record['load_mean'] == expected_mean
