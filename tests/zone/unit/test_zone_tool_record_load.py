# codechi:test zit
"""Record the machine load across a test run and its hang-watch polls."""

import json

import pytest
from dan.zone.record_path import record_path


@pytest.mark.parametrize('loads,expected_start,expected_end,expected_mean', [
    ((1.0, 9.0, 5.0, 3.14), 1.0, 3.1, 4.5),
])
def test_cmd_test_record_load(zone_ports, tmp_path, monkeypatch, patch_zt, loads, expected_start, expected_end, expected_mean):
    from dan.model.process import Result
    from dan.zone.cmd_test_run import cmd_test
    readings = iter(loads)
    zone_ports.load = lambda: next(readings)
    patch_zt('record_hit', lambda *args: (None, ('tree', []), 'hash', None, None))
    patch_zt('commit_state', lambda root: (None, False))
    patch_zt('append_commit_record', lambda *args: None)
    zone_ports.proc.programs['fake-test'] = lambda call: (25, Result(0))
    cmd_test(['--key', 'key', '--', 'fake-test'], ports=zone_ports)
    record = json.loads(zone_ports.files.read_text(record_path(tmp_path, 'key')))
    assert record['load_at_start'] == expected_start
    assert record['load_at_end'] == expected_end
    assert record['load_mean'] == expected_mean
