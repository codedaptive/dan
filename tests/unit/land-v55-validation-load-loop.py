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

loader = importlib.machinery.SourceFileLoader('cl_load_wiring', str(Path(__file__).resolve().parents[2] / 'bin/codeteam-land'))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, 'run', return_value=SimpleNamespace(stdout='', returncode=0)):
    loader.exec_module(cl)


def test_stage6_load_counts_as_pass():
    row = {'commit': 'C', 'result': 'pass', 'tests': [{'name': 't', 'result': 'load'}]}
    assert cl.stage6_passed([row], 'C') is True


@pytest.mark.parametrize('v55', [False, True])
@pytest.mark.parametrize('last_pass,expected', [('P', ({'host': 'remote', 'path': '/clone'}, 'C')), (None, None)])
def test_reserved_host_holds_only_a_needed_run(v55, last_pass, expected):
    # Rule 5 (SPEC v5.5 Stage 7 step 1): a commit that needs no run neither runs nor waits, a reserved host included.
    team = SimpleNamespace(v55=v55, c=lambda key, default: default)
    tier = {'host': 'remote', 'path': '/clone'}
    with patch.object(cl, 'halted', return_value=False), patch.object(cl, 'runner_unmoved', return_value=False), \
         patch.object(cl, 'stage6_target', return_value='C'), patch.object(cl, 'alpha_cfg', return_value=tier), \
         patch.object(cl, 'move_tip', return_value=None), patch.object(cl, 'validation_rows', return_value=[]), \
         patch.object(cl, 'stage_rows', return_value=[]), patch.object(cl, 'validate_due', return_value=True), \
         patch.object(cl, 'unchanged_since_pass', return_value=last_pass), \
         patch.object(cl, 'host_reserved', return_value={'by': 'other', 'until': '0'}):
        assert cl.due_validation(team) == expected


@pytest.mark.parametrize('v55', [False, True])
def test_skip_precedes_stage_admission_and_promotes(v55):
    team = SimpleNamespace(v55=v55)
    row = {'commit': 'C', 'result': 'pass', 'skipped': True, 'last_pass': 'P', 'tests': []}
    with patch.object(cl, 'validation_rows', return_value=[]), \
         patch.object(cl, 'unchanged_since_pass', return_value='P', create=True), \
         patch.object(cl, 'skip_validation', return_value=row, create=True), \
         patch.object(cl, 'stage_admit', side_effect=AssertionError('admission called')), \
         patch.object(cl, 'validate_one', side_effect=AssertionError('suite called')), \
         patch.object(cl, 'promote_validated') as promote:
        assert cl.run_validation_tick(team, {'local': True}, 'C') == (row, None)
    promote.assert_called_once_with(team, 'C', row)


@pytest.mark.parametrize('v55', [False, True])
def test_validate_one_sorts_before_recording_and_excludes_load_findings(tmp_path, v55):
    team = SimpleNamespace(v55=v55, lab=v55, dir=tmp_path, notify=Mock(), c=lambda key, default=None: default)
    tier = {'local': True}
    tests = [{'name': 'a', 'result': 'fail', 'seconds': 2}]
    def sort(team, tier, commit, row):
        row['tests'][0]['result'] = 'load'
        row['result'] = 'pass'
        row['counted_as_passed'] = True
        return ['a']
    with patch.object(cl, 'check_at', return_value={'result': 'fail', 'time': 'now'}), \
         patch.object(cl, 'validation_test_rows', return_value=tests), \
         patch.object(cl, 'sort_failures', side_effect=sort, create=True), \
         patch.object(cl, 'bisect_blame', return_value=None), \
         patch.object(cl, 'apply_validation_findings') as findings:
        row = cl.validate_one(team, tier, 'C')
    assert row['result'] == 'pass'
    assert json.loads((tmp_path / 'validation-results.jsonl').read_text())['tests'][0]['result'] == 'load'
    assert findings.call_args.args[2] == []


def test_run_land_check_overrides_suite_and_sets_log_only_when_given():
    team = SimpleNamespace(zones={}, cfg={}, m={})
    tier = {'path': '/fake', 'host': 'fake', 'suite': 'default suite'}
    response = SimpleNamespace(stdout='{"result":"pass"}', stderr='', returncode=0)
    with patch.object(cl, 'ssh', return_value=response) as ssh, patch.object(cl, 'toolchain_cmd', return_value='fp'), patch.object(cl, 'toolchain_fp', return_value='abc'):
        cl.run_land_check(team, tier, 'C', 'validation')
        default_cmd = ssh.call_args.args[1]
        try:
            cl.run_land_check(team, tier, 'C', 'validation', suite='only this', log='a log')
        except TypeError as error:
            pytest.fail(f'suite and log must be accepted: {error}')
        override_cmd = ssh.call_args.args[1]
    assert 'LAND_LOG=' not in default_cmd
    assert "LAND_LOG='a log'" in override_cmd
    assert "'only this'" in override_cmd
    assert "'default suite'" not in override_cmd


def test_check_at_forwards_suite_log_and_positional_group():
    team = SimpleNamespace(repo=Path('/fake/repo'))
    tier = {'host': 'fake', 'path': '/fake/remote'}
    with patch.object(cl, 'git', return_value=SimpleNamespace(returncode=0)), \
         patch.object(cl, 'ensure_land_check', return_value=None), \
         patch.object(cl, 'run_land_check', return_value={'result': 'pass'}) as run, \
         patch.object(cl, 'now', return_value='now'):
        try:
            cl.check_at(team, tier, 'C', 'validation', suite='only this', log='special')
        except TypeError as error:
            pytest.fail(f'check_at must accept suite and log: {error}')
    assert run.call_args.args[:4] == (team, tier, 'C', 'validation')
    assert run.call_args.kwargs == {'suite': 'only this', 'log': 'special'}


def test_remote_check_uses_distinct_log_before_suite():
    # Only live lines count: a commented-out or dead copy of the assignment must not pass (Kong #7624).
    live = [line.strip() for line in cl.REMOTE_CHECK.splitlines() if line.strip() and not line.strip().startswith('#')]
    assignments = [i for i, line in enumerate(live) if line.startswith('log=')]
    assert [live[i] for i in assignments] == ['log="$HOME/land-check-logs/${LAND_LOG:-$h}.log"']
    suite = next(i for i, line in enumerate(live) if 'sh -c "$suite" > "$log" 2>&1' in line)
    assert assignments[0] < suite
    assert not any('$h.log' in line for line in live)


@pytest.mark.parametrize('only,expected,code', [
    (['integration tests (tests/integration)'], [('integration tests (tests/integration)', 'run-integration')], 0),
    (['validation tests (tests/validation)'], [('validation tests (tests/validation)', 'run-validation')], 0),
    (['missing'], None, 1),
    (None, [('integration tests (tests/integration)', 'run-integration'),
            ('validation tests (tests/validation)', 'run-validation')], 0),
])
def test_validate_suite_selection_and_environment(only, expected, code):
    team = SimpleNamespace(c=lambda key, default: default)
    args = SimpleNamespace(only=only)
    with patch.object(cl, 'folder_at_once', side_effect=lambda tree, folder, group: [(f'{group} tests ({folder})', f'run-{group}')]), \
         patch.object(cl, 'team_env', return_value={'EXISTING': 'yes'}), \
         patch.object(cl, 'run_with_heartbeat', return_value=True) as run:
        with pytest.raises(SystemExit) as exit:
            cl.cmd_validate_suite(team, args)
    assert exit.value.code == code
    if expected is None:
        run.assert_not_called()
    else:
        assert run.call_args.args[1] == expected
        assert run.call_args.args[2] == {'EXISTING': 'yes'}


def test_v54_promotion_accepts_load_row():
    team = SimpleNamespace(v55=False, lab=True, landing='C', repo=Path('/fake'), m={'base': 'main'})
    rows = [{'commit': 'C', 'result': 'pass', 'tests': [{'name': 'a', 'result': 'load'}], 'counted_as_passed': True}]
    with patch.object(cl, 'move_tip', return_value=None), patch.object(cl, 'validation_rows', return_value=rows), \
         patch.object(cl, 'stage_rows', return_value=rows), patch.object(cl, 'set_inner_commits', return_value=[]), \
         patch.object(cl, 'all_findings', return_value=[]), patch.object(cl, 'landed_hashes', return_value={}), \
         patch.object(cl, 'ancestry', return_value=lambda a, b: True), patch.object(cl, 'out', return_value='main'):
        try:
            cl.check_promotion(team, 'C')
        except cl.PromotionRefused as error:
            pytest.fail(f'load failures must not hold promotion: {error}')
        assert cl.promotion_target(team) == 'C'


@pytest.mark.parametrize('v55', [False, True])
def test_real_failure_reaches_open_validation_finding(tmp_path, v55):
    team = SimpleNamespace(v55=v55, lab=v55, dir=tmp_path, repo=tmp_path, notify=Mock(),
                           c=lambda key, default=None: default)
    tests = [{'name': 'a', 'result': 'fail', 'seconds': 2}]
    from contextlib import nullcontext
    with patch.object(cl, 'check_at', return_value={'result': 'fail', 'time': 'now'}), \
         patch.object(cl, 'validation_test_rows', return_value=tests), \
         patch.object(cl, 'validation_rows', return_value=[]), \
         patch.object(cl, 'validation_zone', return_value='app'), \
         patch.object(cl, 'now', return_value='now'), \
         patch.object(cl, 'bisect_blame', return_value=None), \
         patch.object(cl, 'FindingsLock', return_value=nullcontext()), \
         patch.object(cl, 'all_findings', return_value=[]), \
         patch.object(cl, 'open_validation_finding') as opened:
        row = cl.validate_one(team, {'local': True, 'path': tmp_path}, 'C')
    assert row['result'] == 'fail'
    opened.assert_called_once_with(team, 'C', tests[0], 'now', None)
    log = tmp_path / 'load-failures.jsonl'
    assert log.exists(), 'the real failure must be logged'
    assert json.loads(log.read_text())['kind'] == 'real failure'


@pytest.mark.parametrize('scenario,expected', [('unproven', 'unproven'), ('retry-pass', 'pass')])
def test_validate_one_unproven(tmp_path, monkeypatch, scenario, expected):
    team, tier, commit, binary, log = ccjin_fixture(tmp_path, monkeypatch, scenario)
    with patch.object(cl, 'check_at', return_value={'result': 'pass', 'time': 'now'}), \
         patch.object(cl, 'find_tool', return_value=(str(binary), [])), \
         patch.object(cl, 'validation_test_rows', return_value=[]), \
         patch.object(cl, 'bisect_blame', return_value=None), \
         patch.object(cl, 'apply_validation_findings') as findings, \
         patch.object(cl, 'open_validation_finding') as opened:
        row = cl.validate_one(team, tier, commit)
        assert row['result'] == expected
        if scenario == 'unproven':
            assert 'integration-x' in row['detail'] and 'validation-y' in row['detail']
            findings.assert_not_called()
            opened.assert_not_called()
            assert [(c.args[0], c.args[1]) for c in team.notify.call_args_list] == [('creator', 'NOTE')]
            assert commit[:10] in team.notify.call_args.args[2]
            assert 'integration-x' in team.notify.call_args.args[2]
            second = cl.validate_one(team, tier, commit)
            assert second['result'] == 'unproven'
            assert team.notify.call_count == 1
        rows = [json.loads(line) for line in (tmp_path / 'validation-results.jsonl').read_text().splitlines()]
        assert rows == ([row, second] if scenario == 'unproven' else [row])
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    runs = [call for call in calls if call['args'][0] == 'run']
    assert [call['args'][2] for call in runs] == ['integration', 'validation'] * (4 if scenario == 'unproven' else 2)


@pytest.mark.parametrize('rows,target,expected', [
    ([{'commit': 'old', 'result': 'unproven'}], 'old', False),
    ([{'commit': 'old', 'result': 'unproven'}], 'new', True),
])
def test_validate_due_unproven(rows, target, expected):
    assert cl.validate_due(rows, target, 1000, 60) is expected


def ccjin_fixture(tmp_path, monkeypatch, scenario):
    clone = tmp_path / 'clone'
    clone.mkdir()
    subprocess.run(['git', 'init', '-q', str(clone)], check=True)
    subprocess.run(['git', '-C', str(clone), '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                    'commit', '--allow-empty', '-qm', 'test'], check=True)
    commit = subprocess.run(['git', '-C', str(clone), 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    home = tmp_path / 'home'
    (home / 'land-check-logs').mkdir(parents=True)
    monkeypatch.setenv('HOME', str(home))
    log = tmp_path / 'calls.jsonl'
    binary = tmp_path / 'ccjin'
    binary.write_text(f'''#!/usr/bin/env python3
import json, os, pathlib, sys
args = sys.argv[1:]
level = args[2]
log = pathlib.Path({str(log)!r})
previous = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
with log.open('a') as f:
    f.write(json.dumps({{'args': args, 'cwd': os.getcwd(), 'group': os.environ.get('CODETEAM_TEST_GROUP')}}) + "\\n")
scenario = {scenario!r}
if args[0] == 'status':
    count = sum(c['args'] == ['run', '--level', level] for c in previous)
    verdict = 'proven' if scenario == 'proven' and count or scenario == 'retry-pass' and count >= 2 else 'unproven'
    checks = [] if scenario == 'no-checks' else [{{'id': level + ('-x' if level == 'integration' else '-y'), 'verdict': verdict}}]
    print(json.dumps({{'checks': checks, 'problems': []}}))
    sys.exit(0)
sys.exit(1 if scenario == 'fail' and level == 'integration' else 0)
''')
    binary.chmod(0o755)
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, manifest=tmp_path / 'team.toml',
                           m={'env': {'TMPDIR': str(tmp_path)}}, cfg={}, lab=True, notify=Mock(),
                           c=lambda key, default=None: ['jin.toml'] if key == 'root_files' else default)
    return team, {'local': True, 'path': str(clone)}, commit, binary, log


@pytest.mark.parametrize('scenario,expected', [
    ('proven', 'pass'), ('unproven', 'unproven'), ('no-checks', 'pass'), ('fail', 'fail'),
])
def test_ccjin_validate(tmp_path, monkeypatch, scenario, expected):
    team, tier, commit, binary, log = ccjin_fixture(tmp_path, monkeypatch, scenario)
    with patch.object(cl, 'check_at', return_value={'result': 'pass', 'time': 'now'}), \
         patch.object(cl, 'find_tool', return_value=(str(binary), [])):
        result = cl.ccjin_validate(team, tier, commit)
    assert result['result'] == expected
    calls = [json.loads(line) for line in log.read_text().splitlines()]
    assert all(call['cwd'] == tier['path'] and call['group'] == call['args'][2] for call in calls)
    if scenario == 'unproven':
        assert 'integration-x' in result['detail'] and 'validation-y' in result['detail']
    if scenario == 'no-checks':
        assert not [call for call in calls if call['args'][0] == 'run']


if __name__ == '__main__':
    sys.exit(pytest.main([__file__, '-q']))
