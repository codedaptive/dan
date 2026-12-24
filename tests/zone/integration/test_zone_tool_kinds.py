# codechi:test zit
"""Test the opt-in selection of one test kind and its record isolation."""

import json
from pathlib import Path

import pytest
from dan.paths.env_name import env_name
from dan.zone.record_hit import record_hit
from dan.zone.record_path import record_path

ROOT = Path(__file__).resolve().parents[3]
PY, GATED, PLAIN = ("py", "pkg"), ("sh", "pkg/tests/gated.sh"), ("sh", "pkg/tests/plain.sh")
RUN = ("pkg/tests/run.sh", "run.sh")
LAND_A, LAND_B = "tests/unit/land-a.py", "tests/integration/land-b.py"


@pytest.mark.parametrize("rel,owned,group,kinds,expected", [
    ("pkg", False, "unit", True, ([PY, GATED, PLAIN], [RUN])),
    ("pkg", False, "integration", True, ([PY, GATED], [("pkg/tests/plain.sh", "unit"), RUN])),
    ("pkg/tests/plain.sh", False, "integration", True, ([], [("pkg/tests/plain.sh", "unit")])),
    ("pkg/tests/plain.sh", True, "integration", True, ([], [("pkg/tests/plain.sh", "unit")])),
    ("tests", True, "integration", True, ([("script", LAND_B)], [(LAND_A, "unit")])),
    ("pkg", False, "integration", False, ([PY, GATED, PLAIN], [RUN])),
    ("tests", True, "unit", False, ([("script", LAND_A)], [(LAND_B, "integration")])),
    ("tests", True, "integration", False, ([("script", LAND_B)], [(LAND_A, "unit")])),
    ("tests", True, "validation", False, ([], [(LAND_A, "unit"), (LAND_B, "integration")])),
    ("pkg/tests/plain.sh", False, "unit", False, ([PLAIN], [])),
    ("pkg/tests/plain.sh", False, "integration", False, ([PLAIN], [])),
    ("pkg/tests/plain.sh", False, "validation", False, ([PLAIN], [])),
])
def test_plan_by_kind(zone_ports, kinds_tree, rel, owned, group, kinds, expected):
    from dan.zone.plan import plan_tests
    assert plan_tests(kinds_tree / rel, rel, owned, group, kinds=kinds, ports=zone_ports) == expected


@pytest.mark.parametrize('switch,inherited,group', [
    ('1', '/inherited', 'integration'), (' 1 ', None, 'validation'),
    (None, None, 'unit'), ('', '/inherited', 'unit'),
    ('0', '/inherited', 'integration'), ('yes', None, 'validation'),
])
def test_pytest_command_and_pythonpath_follow_switch(zone_ports, kinds_tree, monkeypatch, patch_zt, switch, inherited, group):
    for name in (env_name("CODETEAM_KINDS_BY_NAME"), 'PYTHONPATH', 'GROUP', env_name("CODETEAM_OWNS")):
        zone_ports.env.pop(name, None)
    if switch is not None:
        zone_ports.env[env_name("CODETEAM_KINDS_BY_NAME")] = switch
    if inherited is not None:
        zone_ports.env['PYTHONPATH'] = inherited
    zone_ports.env[env_name("CODETEAM_TEST_GROUP")] = group
    zone_ports.env['ZONE_PYTHON'] = 'fixed-python'

    from dan.zone.cmd_test_one import cmd_test_one
    calls = []

    def run(runs, cmd, py, root, env, target, *, ports):
        calls.append((cmd + ['pkg'], env))
        assert ('py', 'pkg') in runs
        return 0

    monkeypatch.setattr("dan.zone.cmd_test_one.run_planned", run)
    assert cmd_test_one(['pkg'], ports=zone_ports) == 0
    cmd, env = next(call for call in calls if call[0][0] == 'fixed-python')
    assert env.get('PYTHONPATH') == inherited
    assert cmd[-1] == 'pkg'
    assert '--rootdir=.' in cmd and '--durations=0' in cmd and '--durations-min=0' in cmd
    if switch is not None and switch.strip() == '1':
        assert cmd[1] == str(ROOT / 'bin/zone-pytest')
        assert [arg for arg in cmd if arg.startswith('--codeteam-kind=')] == [f'--codeteam-kind={group}']
    else:
        assert cmd[1:3] == ['-m', 'pytest']
        assert not any(arg.startswith('--codeteam-kind=') for arg in cmd)


def test_cmd_test_one_reports_helper_module(zone_ports, plan_tree, monkeypatch, patch_zt, capsys):
    from dan.zone.cmd_test_one import cmd_test_one

    zone_ports.env[env_name("CODETEAM_TEST_GROUP")] = "integration"
    zone_ports.files.write_atomic(
        plan_tree / "zone/tests/integration/real_requests.py",
        "import subprocess\n\ndef real_request(tmp_path):\n    return subprocess.run\n",
    )
    calls = []

    def run(runs, cmd, py, root, env, target, *, ports):
        calls.append(runs)
        return 0

    monkeypatch.setattr("dan.zone.cmd_test_one.run_planned", run)
    assert cmd_test_one(["zone"], ports=zone_ports) == 0
    output = capsys.readouterr().out
    assert "zone/tests/integration/real_requests.py is a helper module" in output
    assert "the helper group's" not in output
    assert calls == [[("py", "zone"), ("script", "zone/tests/integration/land-alpha.py"),
                      ("sh", "zone/tests/guard.sh")]]


@pytest.mark.parametrize('record_kind,switch,hit', [
    (None, None, True), (None, '1', False), ('by-name', '1', True), ('by-name', None, False),
])
@pytest.mark.parametrize('branch', ['whole', 'restamp'])
def test_record_hit_requires_matching_kind_in_both_branches(zone_ports, tmp_path, patch_zt, record_kind, switch, hit, branch):
    zone_ports.env.pop(env_name("CODETEAM_KINDS_BY_NAME"), None)
    if switch is not None:
        zone_ports.env[env_name("CODETEAM_KINDS_BY_NAME")] = switch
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
    zone_ports.files.write_atomic(path, json.dumps(rec))
    actual = record_hit(tmp_path, 'key', 's', 'pkg', 'run', ports=zone_ports)[0]
    assert (actual is not None) is hit
    if not hit:
        assert json.loads(zone_ports.files.read_text(path)) == rec


@pytest.mark.parametrize('switch,expected', [(None, None), ('1', 'by-name'), ('0', None)])
def test_cmd_test_records_only_enabled_kind(zone_ports, tmp_path, patch_zt, switch, expected):
    zone_ports.env.pop(env_name("CODETEAM_KINDS_BY_NAME"), None)
    if switch is not None:
        zone_ports.env[env_name("CODETEAM_KINDS_BY_NAME")] = switch
    patch_zt('record_hit', lambda *args: (None, ('tree', []), 'hash', None, None))
    patch_zt('commit_state', lambda root: (None, False))
    patch_zt('append_commit_record', lambda *args: None)
    from dan.model.process import Result
    from dan.zone.cmd_test_run import cmd_test
    zone_ports.proc.programs['fake-test'] = lambda call: (0, Result(0))
    assert cmd_test(['--key', 'key', '--', 'fake-test'], ports=zone_ports) == 0
    record = json.loads(zone_ports.files.read_text(record_path(tmp_path, 'key')))
    assert record['result'] == 'PASS'
    if expected is None:
        assert 'kinds' not in record
    else:
        assert record.get('kinds') == expected
