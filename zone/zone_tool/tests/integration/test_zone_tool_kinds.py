"""Test the opt-in selection of one test kind and its record isolation."""

import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from zone_tool.record_hit import record_hit
from zone_tool.record_path import record_path

ROOT = Path(__file__).resolve().parents[4]
PY, GATED, PLAIN = ("py", "pkg"), ("sh", "pkg/tests/gated.sh"), ("sh", "pkg/tests/plain.sh")
RUN = ("pkg/tests/run.sh", "run.sh")
LAND_A, LAND_B = "tests/unit/land-a.py", "tests/integration/land-b.py"


@pytest.mark.parametrize("rel,owned,group,kinds,expected", [
    ("pkg", False, "unit", True, ([PY, GATED, PLAIN], [RUN])),
    ("pkg", False, "integration", True, ([PY, GATED], [("pkg/tests/plain.sh", "unit"), RUN])),
    ("pkg", False, "validation", True, ([PY, GATED], [("pkg/tests/plain.sh", "unit"), RUN])),
    ("pkg/tests/plain.sh", False, "integration", True, ([], [("pkg/tests/plain.sh", "unit")])),
    ("pkg/tests/plain.sh", True, "integration", True, ([], [("pkg/tests/plain.sh", "unit")])),
    ("tests", True, "integration", True, ([("script", LAND_B)], [(LAND_A, "unit")])),
    ("pkg", False, "unit", False, ([PY, GATED, PLAIN], [RUN])),
    ("pkg", False, "integration", False, ([PY, GATED, PLAIN], [RUN])),
    ("pkg", False, "validation", False, ([PY, GATED, PLAIN], [RUN])),
    ("tests", True, "unit", False, ([("script", LAND_A)], [(LAND_B, "integration")])),
    ("tests", True, "integration", False, ([("script", LAND_B)], [(LAND_A, "unit")])),
    ("tests", True, "validation", False, ([], [(LAND_A, "unit"), (LAND_B, "integration")])),
    ("pkg/tests/plain.sh", False, "unit", False, ([PLAIN], [])),
    ("pkg/tests/plain.sh", False, "integration", False, ([PLAIN], [])),
    ("pkg/tests/plain.sh", False, "validation", False, ([PLAIN], [])),
])
def test_plan_by_kind(zt, kinds_tree, rel, owned, group, kinds, expected):
    assert zt._test_one_plan(kinds_tree / rel, rel, owned, group, kinds=kinds) == expected


@pytest.mark.parametrize('switch,inherited,group', [
    ('1', '/inherited', 'integration'), (' 1 ', None, 'validation'),
    (None, None, 'unit'), ('', '/inherited', 'unit'),
    ('0', '/inherited', 'integration'), ('yes', None, 'validation'),
])
def test_pytest_command_and_pythonpath_follow_switch(zt, kinds_tree, monkeypatch, patch_zt, switch, inherited, group):
    for name in ('CODETEAM_KINDS_BY_NAME', 'PYTHONPATH', 'GROUP', 'CODETEAM_OWNS'):
        monkeypatch.delenv(name, raising=False)
    if switch is not None:
        monkeypatch.setenv('CODETEAM_KINDS_BY_NAME', switch)
    if inherited is not None:
        monkeypatch.setenv('PYTHONPATH', inherited)
    monkeypatch.setenv('CODETEAM_TEST_GROUP', group)
    monkeypatch.setenv('ZONE_PYTHON', 'fixed-python')
    patch_zt('top', lambda: kinds_tree)
    monkeypatch.setattr(zt.os, 'getcwd', lambda: str(kinds_tree))
    calls = []
    monkeypatch.setattr(zt.subprocess, 'run', lambda cmd, **kw: calls.append((cmd, kw['env'])) or SimpleNamespace(returncode=0))

    class Popen:
        def __init__(self, cmd, **kw):
            calls.append((cmd, kw['env']))
            self.stdout = iter(())

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def wait(self):
            return 0

    monkeypatch.setattr(zt.subprocess, 'Popen', Popen)
    assert zt.cmd_test_one(['pkg']) == 0
    cmd, env = next(call for call in calls if call[0][0] == 'fixed-python')
    if switch is not None and switch.strip() == '1':
        assert cmd == ['fixed-python', '-m', 'pytest', '-q', '-p', 'no:cacheprovider',
                       '--durations=0', '--durations-min=0', '--rootdir=.',
                       '-p', 'codeteam_kinds_pytest', f'--codeteam-kind={group}', 'pkg']
        assert env['PYTHONPATH'] == str(ROOT / 'share') + (os.pathsep + inherited if inherited is not None else '')
    else:
        assert cmd == ['fixed-python', '-m', 'pytest', '-q', '-p', 'no:cacheprovider',
                       '--durations=0', '--durations-min=0', '--rootdir=.', 'pkg']
        assert env.get('PYTHONPATH') == inherited


@pytest.mark.parametrize('record_kind,switch,hit', [
    (None, None, True), (None, '1', False), ('by-name', '1', True), ('by-name', None, False),
])
@pytest.mark.parametrize('branch', ['whole', 'restamp'])
def test_record_hit_requires_matching_kind_in_both_branches(tmp_path, monkeypatch, patch_zt, record_kind, switch, hit, branch):
    monkeypatch.delenv('CODETEAM_KINDS_BY_NAME', raising=False)
    if switch is not None:
        monkeypatch.setenv('CODETEAM_KINDS_BY_NAME', switch)
    patch_zt('snapshot', lambda root: ('tree', []))
    patch_zt('scope_dirs', lambda root, arg: ['pkg!rust'])
    patch_zt('code_hash', lambda root, scope, snap: {
        None: 'whole-now', ('pkg!rust',): 'narrow-now', ('pkg',): 'wide-now',
    }[tuple(scope) if scope is not None else None])
    rec = {'result': 'PASS', 'salt': 's', 'command': 'run', 'hash': 'whole-now'}
    if branch == 'restamp':
        rec.update(hash='old-whole', scope=['pkg'], scope_hash='wide-now')
    if record_kind is not None:
        rec['kinds'] = record_kind
    path = record_path(tmp_path, 'key')
    path.write_text(json.dumps(rec))
    actual = record_hit(tmp_path, 'key', 's', 'pkg', 'run')[0]
    assert (actual is not None) is hit
    if not hit:
        assert json.loads(path.read_text()) == rec


@pytest.mark.parametrize('switch,expected', [(None, None), ('1', 'by-name'), ('0', None), ('yes', None)])
def test_cmd_test_records_only_enabled_kind(zt, tmp_path, monkeypatch, patch_zt, switch, expected):
    monkeypatch.delenv('CODETEAM_KINDS_BY_NAME', raising=False)
    if switch is not None:
        monkeypatch.setenv('CODETEAM_KINDS_BY_NAME', switch)
    patch_zt('top', lambda: tmp_path)
    patch_zt('record_hit', lambda *args: (None, ('tree', []), 'hash', None, None))
    patch_zt('commit_state', lambda root: (None, False))
    patch_zt('append_commit_record', lambda *args: None)
    patch_zt('hang_wait', lambda *args: (0, None))
    monkeypatch.setattr(zt.subprocess, 'Popen', lambda *args, **kwargs: SimpleNamespace(stdout=[], pid=123))
    assert zt.cmd_test(['--key', 'key', '--', 'fake-test']) == 0
    record = json.loads(record_path(tmp_path, 'key').read_text())
    assert record['result'] == 'PASS'
    if expected is None:
        assert 'kinds' not in record
    else:
        assert record.get('kinds') == expected
