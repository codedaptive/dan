# codechi:test zit
"""Test the opt-in selection of one test kind and its record isolation."""

import json
from pathlib import Path

import pytest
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
    for name in ('CODETEAM_KINDS_BY_NAME', 'PYTHONPATH', 'GROUP', 'CODETEAM_OWNS'):
        zone_ports.env.pop(name, None)
    if switch is not None:
        zone_ports.env['CODETEAM_KINDS_BY_NAME'] = switch
    if inherited is not None:
        zone_ports.env['PYTHONPATH'] = inherited
    zone_ports.env['CODETEAM_TEST_GROUP'] = group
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


@pytest.mark.parametrize('record_kind,switch,hit', [
    (None, None, True), (None, '1', False), ('by-name', '1', True), ('by-name', None, False),
])
@pytest.mark.parametrize('branch', ['whole', 'restamp'])
def test_record_hit_requires_matching_kind_in_both_branches(zone_ports, tmp_path, patch_zt, record_kind, switch, hit, branch):
    zone_ports.env.pop('CODETEAM_KINDS_BY_NAME', None)
    if switch is not None:
        zone_ports.env['CODETEAM_KINDS_BY_NAME'] = switch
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
    zone_ports.env.pop('CODETEAM_KINDS_BY_NAME', None)
    if switch is not None:
        zone_ports.env['CODETEAM_KINDS_BY_NAME'] = switch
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


@pytest.mark.parametrize("group,owns,target,targets,ignored,skipped,sources", [
    pytest.param("unit", None, "pkg", ["pkg"], ["pkg/tests/integration", "pkg/tests/validation"], [
        "skipped 1 test file(s) in pkg/tests/integration: the integration group's",
        "skipped 1 test file(s) in pkg/tests/validation: the validation group's",
    ], None, id="folder-kinds-unset"),
    pytest.param("unit", None, "pkg/tests/validation/test_v.py", ["pkg/tests/validation/test_v.py"], [], [], None,
                 id="file-kinds-unset"),
    pytest.param("integration", None, "pkg", ["pkg"], ["pkg/tests/unit", "pkg/tests/validation"], [
        "skipped 1 test file(s) in pkg/tests/unit: the unit group's",
        "skipped 1 test file(s) in pkg/tests/validation: the validation group's",
    ], None, id="integration-folder-kinds-unset"),
    pytest.param("unit", "pkg", ".", ["pkg"], ["pkg/tests/integration", "pkg/tests/validation"], [
        "skipped 1 test file(s) in pkg/tests/integration: the integration group's",
        "skipped 1 test file(s) in pkg/tests/validation: the validation group's",
    ], None, id="owned-folder-kinds-unset"),
    pytest.param("unit", "test_root.py", ".", ["test_root.py"], [], [], {"test_root.py": "def test_x(): pass\n"}, id="root-test-only"),
    pytest.param("unit", None, "bin/dan", ["bin/dan"], [
        "bin/dan/contracts/integration", "bin/dan/contracts/validation", "bin/dan/integration", "bin/dan/landing/validation",
    ], [
        "skipped 1 test file(s) in bin/dan/contracts/integration: the integration group's",
        "skipped 1 test file(s) in bin/dan/contracts/integration/program: the integration group's",
        "skipped 1 test file(s) in bin/dan/contracts/validation: the validation group's",
        "skipped 1 test file(s) in bin/dan/integration/tests: the integration group's",
    ], "bin-dan", id="bin-dan-unit"),
    pytest.param("integration", None, "bin/dan", ["bin/dan", "bin/dan/contracts/integration", "bin/dan/integration"], [
        "bin/dan/contracts/integration", "bin/dan/contracts/validation", "bin/dan/integration", "bin/dan/landing/validation",
    ], ["skipped 1 test file(s) in bin/dan/contracts/validation: the validation group's"], "bin-dan", id="bin-dan-integration"),
    pytest.param("integration", "pkg:pkg/tests/integration", ".", ["pkg", "pkg/tests/integration"],
                 ["pkg/tests/integration", "pkg/tests/unit"],
                 ["skipped 1 test file(s) in pkg/tests/unit: the unit group's"], {
                     "pkg/tests/test_plain.py": "", "pkg/tests/unit/test_u.py": "",
                     "pkg/tests/integration/test_i.py": "",
                 }, id="overlapping-owned-integration"),
])
def test_folder_run_leaves_out_other_kinds(zone_ports, bin_dan_sources, group, owns, target, targets, ignored, skipped, sources):
    from dan.model.process import Result
    from dan.testing.zone import Checkout, sample_checkout
    from dan.zone.cmd_test_one import cmd_test_one

    if sources is not None:
        checkout = Checkout(zone_ports, bin_dan_sources if sources == "bin-dan" else sources)
    else:
        checkout = sample_checkout(zone_ports)
        for kind, name in (("unit", "u"), ("integration", "i"), ("validation", "v")):
            checkout.write(f"pkg/tests/{kind}/test_{name}.py", "def test_x(): pass\n")
    p = checkout.ports
    for name in ("CODETEAM_KINDS_BY_NAME", "PYTEST_ARGS", "CODETEAM_OWNS"):
        p.env.pop(name, None)
    p.env.update(ZONE_PYTHON="py3", GROUP=group)
    if owns is not None:
        p.env["CODETEAM_OWNS"] = owns
    calls = []

    def collect(call):
        calls.append((call.argv[-1], sorted(a[9:] for a in call.argv if a.startswith("--ignore="))))
        return 0, Result(0, b"1 passed in 0.01s\n")

    p.proc.programs["py3"] = collect
    result = checkout.run(cmd_test_one, target)
    assert result.returncode == 0, result.stdout + result.stderr
    assert [call[0] for call in calls] == targets
    assert [call[1] for call in calls] == [ignored for _ in targets]
    lines = [line for line in result.stdout.splitlines() if line.startswith("skipped ")]
    assert len(lines) == len(skipped)
    for expected in skipped:
        assert any(expected in line for line in lines)
