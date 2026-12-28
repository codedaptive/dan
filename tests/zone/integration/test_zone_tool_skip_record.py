# codechi:test zit
"""Skip-bearing records cannot answer a run or unlock a whole rerun."""
import json
import sys

import pytest
from dan.zone._key_groups import _key_groups
from dan.zone._key_parts import _key_parts
from dan.zone.lane_whole_unlocked import lane_whole_unlocked
from dan.zone.record_hit import record_hit
from dan.zone.record_path import record_path


@pytest.mark.parametrize('branch', ['whole', 'restamp'])
@pytest.mark.parametrize('extra,hit', [
    pytest.param({'skipped': 1}, False, id='field-skipped'),
    pytest.param({'skipped': 0, 'tail': ['2 passed, 1 skipped in 0.03s']}, True, id='field-zero-wins'),
    pytest.param({'tail': ['2 passed, 1 skipped in 0.03s']}, False, id='legacy-skipped'),
    pytest.param({'tail': ['==== 3 passed, 2 skipped, 1 deselected in 0.10s ====']}, False, id='legacy-decorated'),
    pytest.param({'tail': ['3 passed in 0.10s']}, True, id='legacy-clean'),
])
def test_record_hit(zone_ports, tmp_path, patch_zt, branch, extra, hit):
    patch_zt('snapshot', lambda root: ('tree', []))
    patch_zt('scope_dirs', lambda root, arg: ['pkg!rust'])
    patch_zt('code_hash', lambda root, scope, snap: {
        None: 'whole-now', ('pkg!rust',): 'narrow-now', ('pkg',): 'wide-now',
    }[tuple(scope) if scope is not None else None])
    rec = {'result': 'PASS', 'salt': 's', 'command': 'run', 'hash': 'whole-now', **extra}
    if branch == 'restamp':
        rec.update(hash='old-whole', scope=['pkg'], scope_hash='wide-now')
    path = record_path(tmp_path, 'key')
    original = json.dumps(rec)
    zone_ports.files.write_atomic(path, original)
    actual = record_hit(tmp_path, 'key', 's', 'pkg', 'run', ports=zone_ports)[0]
    assert (actual is not None) is hit
    if not hit and branch == 'restamp':
        assert zone_ports.files.read_text(path) == original


@pytest.mark.parametrize('source,skipped', [
    pytest.param('def test_pass(): pass\n', 0, id='clean'),
    pytest.param('import pytest\ndef test_pass(): pass\ndef test_skip(): pytest.skip("missing")\n', 1, id='mixed'),
])
def test_cmd_test(real_zone, source, skipped):
    root, _, run = real_zone
    (root / 'test_sample.py').write_text(source)
    result = run('test', '--key', 'k', '--', sys.executable, '-m', 'pytest', '-q', 'test_sample.py')
    assert result.returncode == 0, result.stdout + result.stderr
    record = json.loads(record_path(root, 'k').read_text())
    assert record['result'] == 'PASS'
    assert record['skipped'] == skipped


@pytest.mark.parametrize('extra,unlocked', [
    pytest.param({'skipped': 1}, False, id='field-skipped'),
    pytest.param({'skipped': 0}, True, id='field-clean'),
    pytest.param({'tail': ['2 passed, 1 skipped in 0.03s']}, False, id='legacy-skipped'),
    pytest.param({'skipped': 0, 'tail': ['2 passed, 1 skipped in 0.03s']}, True, id='field-zero-wins'),
])
def test_lane_whole_unlocked(zone_ports, tmp_path, extra, unlocked):
    zone_ports.files.ensure_folder(tmp_path / 'pk')
    zone_ports.files.write_atomic(tmp_path / 'pk/test_a.py', 'test')
    failed = {'key': 'one pk', 'result': 'FAIL', 'time': '2026-11-06T10:00:00+00:00',
              'tail': ['FAIL pk/test_a.py (exit 1)']}
    passed = {'key': 'one pk -k x', 'result': 'PASS', 'time': '2026-11-06T10:05:00+00:00', **extra}
    zone_ports.files.write_atomic(tmp_path / '.test-record-p.json', json.dumps(passed))
    assert lane_whole_unlocked(tmp_path, 'one pk', 'pk', failed, _key_parts, _key_groups, ports=zone_ports) is unlocked
