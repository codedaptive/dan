# codechi:test rit
"""Stage 7 skips, load-failure sorting, and rerun inputs."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from dan.landing.validation import check, history, promotion, runner, validate
from dan.landing.validation.remote_check import REMOTE_CHECK
from dan.testing.landing_jobs import isolate
from dan.testing.validation import validation_inputs
from dan.fakes.team import RequestTeam


def test_stage6_load_counts_as_pass():
    row = {'commit': 'C', 'result': 'pass', 'tests': [{'name': 't', 'result': 'load'}]}
    assert history.stage6_passed([row], 'C') is True


@pytest.mark.parametrize('v55', [False, True])
@pytest.mark.parametrize('last_pass,expected', [('P', ({'host': 'remote', 'path': '/clone'}, 'C')), (None, None)])
def test_reserved_host_holds_only_a_needed_run(v55, last_pass, expected):
    # Rule 5 (SPEC v5.5 Stage 7 step 1): a commit that needs no run neither runs nor waits, a reserved host included.
    tier = {'host': 'remote', 'path': '/clone'}
    ports = validation_inputs(halted=lambda _: False, unchanged_since_pass=lambda *_: last_pass)
    team = RequestTeam(ports)
    team.v55 = v55
    with patch.object(runner, 'stage6_target', return_value='C'), patch.object(runner, 'alpha_cfg', return_value=tier), \
            patch.object(runner, 'validation_rows', return_value=[]), patch.object(runner, 'validate_due', return_value=True), \
            patch.object(runner, 'host_reserved', return_value={'by': 'other', 'until': '0'}):
        assert runner.due_validation(ports, team) == expected


@pytest.mark.parametrize('v55', [False, True])
def test_skip_precedes_stage_admission_and_promotes(v55):
    ports = validation_inputs(unchanged_since_pass=lambda *_: 'P', comment_only_squash=lambda *_: False)
    team = RequestTeam(ports)
    team.v55 = v55
    row = {'commit': 'C', 'result': 'pass', 'skipped': True, 'last_pass': 'P', 'tests': []}
    ports.skip_validation = Mock(return_value=row)
    with patch.object(runner, 'stage_admit', side_effect=AssertionError('admission called')), \
            patch.object(runner, 'validate_one', side_effect=AssertionError('suite called')), \
            patch.object(runner, 'promote_validated') as promote:
        assert runner.run_validation_tick(ports, team, {'local': True}, 'C') == (row, None)
    promote.assert_called_once_with(ports, team, 'C', row)


@pytest.mark.parametrize('has_pass,comment_only', [(True, True), (True, False), (False, True)],
                         ids=['comments-only', 'normal', 'no-pass'])
def test_validation_tick_skips_comment_only_proof(has_pass, comment_only):
    ports = validation_inputs()
    team = RequestTeam(ports)
    team.m = {'land': {'jin': 2, 'v55': True}}
    team.lab = False
    tier = {'local': True}
    if has_pass:
        answer = {'exit': 0, 'inventory': 0, 'answered': 0, 'ran': 0, 'remaining': 0,
                  'tests': [], 'refusal': None, 'findings': [], 'feedback': []}
        with patch.object(validate, 'prove_commit', return_value=answer), \
                patch.object(validate, 'apply_validation_findings'):
            validate.validate_one(ports, team, tier, 'P')
    with patch.object(runner, 'comment_only_squash', return_value=comment_only) as check_docs, \
            patch.object(runner, 'validate_one', return_value={'commit': 'C', 'result': 'pass', 'tests': []}) as run:
        runner.run_validation_tick(ports, team, tier, 'C')
    if has_pass:
        check_docs.assert_called_once_with(ports, team, 'C', base='P')
    else:
        check_docs.assert_not_called()
    if has_pass and comment_only:
        run.assert_not_called()
        assert history.validate_due(history.validation_rows(ports, team), 'C', ports.clock.now(), 3600) is False
    else:
        run.assert_called_once_with(ports, team, tier, 'C')
    if has_pass:
        rows = [json.loads(line) for line in ports.files.read_text(team.dir / 'validation-results.jsonl').splitlines()]
        assert rows[0]['commit'] == 'P' and rows[0].get('result') == 'pass'
        if comment_only:
            assert len(rows) == 2 and rows[1]['commit'] == 'C'


def test_validation_tick_runs_only_unpassed_platform():
    ports = validation_inputs()
    team = RequestTeam(ports)
    team.m = {'land': {'jin': 2, 'v55': True}}
    team.lab = False
    tier = {'local': True, 'suite': 's', 'platforms': {'macos': {}, 'windows': {'host': 'gamma'}}}
    prior = [
        {'commit': 'C', 'result': 'pass', 'platform': 'macos', 'tests': [], 'result_ids': ['mac']},
        {'commit': 'C', 'result': 'fail', 'platform': 'windows', 'tests': [], 'result_ids': ['win']},
    ]
    path = team.dir / 'validation-results.jsonl'
    ports.files.write_text(path, ''.join(json.dumps(row) + '\n' for row in prior))
    with patch.object(runner, 'comment_only_squash', return_value=False), \
            patch.object(runner, 'unchanged_since_pass', return_value=None), \
            patch.object(runner, 'validate_one', return_value={'commit': 'C', 'result': 'pass', 'tests': []}) as run:
        runner.run_validation_tick(ports, team, tier, 'C')
    assert run.call_count == 1
    args = run.call_args.args
    assert args[0] is ports and args[1] is team and args[3] == 'C'
    assert args[2]['platform'] == 'windows'
    assert args[2]['host'] == 'gamma'
    assert args[2]['local'] is True and args[2]['suite'] == 's'
    assert [json.loads(line) for line in ports.files.read_text(path).splitlines()] == prior


@pytest.mark.parametrize('exit_code,refusal,findings,details,remaining,tests', [
    (3, 'no base', [], ['no base'], 0, []),
    (2, None, ['inventory unavailable'], ['inventory unavailable'], 0, []),
    (1, None, [], ['x', 'y'], 2, [
        {'test': 'x', 'result_id': None, 'outcome': 'unproven', 'answered': False, 'disputed': False, 'seconds': None},
        {'test': 'y', 'result_id': None, 'outcome': 'unproven', 'answered': False, 'disputed': False, 'seconds': None},
    ]),
], ids=['refusal', 'finding', 'pending'])
def test_validation_records_and_notifies_unproven_once(exit_code, refusal, findings, details, remaining, tests):
    ports = validation_inputs()
    team = RequestTeam(ports)
    team.m = {'land': {'jin': 2, 'v55': True}}
    team.lab = False
    answer = {'exit': exit_code, 'inventory': 0, 'answered': 0, 'ran': 0, 'remaining': remaining,
              'tests': tests, 'refusal': refusal, 'findings': findings, 'feedback': []}
    with patch.object(validate, 'prove_commit', return_value=answer) as prove:
        for count in (1, 2):
            validate.validate_one(ports, team, {'local': True}, 'C')
            assert prove.call_count == count
            if count == 1:
                assert history.validate_due(history.validation_rows(ports, team), 'C', ports.clock.now(), 3600) is False
    path = team.dir / 'validation-results.jsonl'
    rows = [json.loads(line) for line in ports.files.read_text(path).splitlines()]
    assert len(rows) == 2
    assert all(row['commit'] == 'C' and row.get('result') == 'unproven' and row['exit'] == exit_code
               and all(detail in row['detail'] for detail in details) for row in rows)
    assert len(team.notifications) == 1


@pytest.mark.parametrize('v55', [False, True])
def test_validate_one_sorts_before_recording_and_excludes_load_findings(v55):
    ports = validation_inputs(runs_ccjin=lambda _: False, bisect_blame=lambda *_: None)
    team = RequestTeam(ports)
    team.v55 = team.lab = v55
    tier = {'local': True}
    tests = [{'name': 'a', 'result': 'fail', 'seconds': 2}]

    def sort(team, tier, commit, row):
        row['tests'][0]['result'] = 'load'
        row['result'] = 'pass'
        row['counted_as_passed'] = True
        return ['a']

    ports.sort_failures = sort
    with patch.object(validate, 'check_at', return_value={'result': 'fail', 'time': 'now'}), \
            patch.object(validate, 'validation_test_rows', return_value=tests), \
            patch.object(validate, 'apply_validation_findings') as findings:
        row = validate.validate_one(ports, team, tier, 'C')
    assert row['result'] == 'pass'
    assert json.loads(ports.files.read_text(team.dir / 'validation-results.jsonl'))['tests'][0]['result'] == 'load'
    assert findings.call_args.args[3] == []


def test_run_land_check_overrides_suite_and_sets_log_only_when_given():
    team = SimpleNamespace(zones={}, cfg={}, m={}, root=Path('/home/user/devlop/team-demo'))
    tier = {'path': '/fake', 'host': 'fake', 'suite': 'default suite'}
    response = SimpleNamespace(stdout='{"result":"pass"}', stderr='', returncode=0)
    ports = validation_inputs(hang_settings=lambda cfg: {})
    with patch.object(check, 'ssh', return_value=response) as ssh, patch.object(check, 'toolchain_cmd', return_value='fp'), \
            patch.object(check, 'toolchain_fp', return_value='abc'):
        check.run_land_check(ports, team, tier, 'C', 'validation')
        default_cmd = ssh.call_args.args[2]
        check.run_land_check(ports, team, tier, 'C', 'validation', suite='only this', log='a log')
        override_cmd = ssh.call_args.args[2]
    assert '''LAND_LOGS="$HOME"/'devlop/team-demo/creator/land-check-logs' ''' in default_cmd
    assert '''LAND_LOGS="$HOME"/'devlop/team-demo/creator/land-check-logs' ''' in override_cmd
    assert '/home/user' not in default_cmd and '/home/user' not in override_cmd
    assert "CARGO_INCREMENTAL=0" in default_cmd and "CARGO_INCREMENTAL=0" in override_cmd
    assert 'LAND_LOG=' not in default_cmd
    assert "LAND_LOG='a log'" in override_cmd
    assert "'only this'" in override_cmd
    assert "'default suite'" not in override_cmd


def test_check_at_forwards_suite_log_and_positional_group():
    team = SimpleNamespace(repo=Path('/fake/repo'), m={})
    tier = {'host': 'fake', 'path': '/fake/remote'}
    ports = validation_inputs(git=Mock(return_value=SimpleNamespace(returncode=0)), now=lambda: 'now')
    with patch.object(check, 'ensure_land_check', return_value=None), \
            patch.object(check, 'run_land_check', return_value={'result': 'pass'}) as run:
        check.check_at(ports, team, tier, 'C', 'validation', suite='only this', log='special')
    run.assert_called_once_with(ports, team, tier, 'C', 'validation', suite='only this', log='special')


def test_remote_check_uses_distinct_log_before_suite():
    live = [line.strip() for line in REMOTE_CHECK.splitlines() if line.strip() and not line.strip().startswith('#')]
    assignments = [i for i, line in enumerate(live) if line.startswith('log=')]
    assert [live[i] for i in assignments] == ['log="$LAND_LOGS/${LAND_LOG:-$h}.log"']
    assert 'mkdir -p "$LAND_LOGS"' in live
    assert not any('land-check-logs' in line for line in live)
    suite = next(i for i, line in enumerate(live) if 'sh -c "$suite" > "$log" 2>&1' in line)
    assert assignments[0] < suite
    assert not any('$h.log' in line for line in live)


def test_v54_promotion_accepts_load_row():
    team = SimpleNamespace(v55=False, lab=True, landing='C', repo=Path('/fake'), m={'base': 'main'})
    rows = [{'commit': 'C', 'result': 'pass', 'tests': [{'name': 'a', 'result': 'load'}], 'counted_as_passed': True}]
    ports = validation_inputs(set_inner_commits=lambda _: [],
                              all_findings=lambda _: [], read_landing_rows=lambda _: [], out=lambda *_: 'main')
    with patch.object(promotion, 'validation_rows', return_value=rows), \
            patch.object(promotion, 'ancestry', return_value=lambda a, b: True):
        promotion.check_promotion(ports, team, 'C')
        assert promotion.promotion_target(ports, team) == 'C'


@pytest.mark.parametrize('rows,target,platforms,expected', [
    ([{'commit': 'old', 'result': 'unproven'}], 'old', None, False),
    ([{'commit': 'old', 'result': 'unproven'}], 'new', None, True),
    pytest.param([{'commit': 'old', 'result': 'no checks'}], 'old', None, False, id='no-checks-same-tip'),
    pytest.param([{'commit': 'old', 'result': 'no checks'}], 'new', None, True, id='no-checks-new-tip'),
    pytest.param([{'commit': 'old', 'result': 'could not run', 'time': '1970-01-01T00:00:00+00:00',
                   'detail': 'ran nothing: the suite recorded no test'}], 'old', None, False, id='ran-nothing-same-tip'),
    pytest.param([{'commit': 'old', 'result': 'could not run', 'time': '1970-01-01T00:00:00+00:00',
                   'detail': 'ran nothing: the suite recorded no test'}], 'new', None, True, id='ran-nothing-new-tip'),
    pytest.param([{'commit': 'old', 'result': 'could not run', 'time': '1970-01-01T00:00:00+00:00',
                   'detail': 'jin refused: ting-not-ready'}], 'old', None, True, id='tool-fault-same-tip'),
    pytest.param([{'commit': 'C', 'result': 'pass', 'platform': 'macos'},
                  {'commit': 'C', 'result': 'error', 'platform': 'windows', 'time': '1970-01-01T00:00:00+00:00'}],
                 'C', ['macos', 'windows'], True, id='windows-error-retry-due'),
    pytest.param([{'commit': 'C', 'result': 'pass', 'platform': 'macos'},
                  {'commit': 'C', 'result': 'fail', 'platform': 'windows'}],
                 'C', ['macos', 'windows'], False, id='windows-hard-fail-waits'),
])
def test_validate_due_waits_for_new_tip_or_tool_fault(rows, target, platforms, expected):
    if platforms is None:
        assert history.validate_due(rows, target, 1000, 60) is expected
    else:
        assert history.validate_due(rows, target, 1000, 60, platforms=platforms) is expected


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, check, 'git', 'now')
    isolate(monkeypatch, history, 'read_landing_rows')
    isolate(monkeypatch, promotion, 'all_findings', 'git', 'now', 'out', 'read_landing_rows', 'set_inner_commits')
    isolate(monkeypatch, runner, 'comment_only_squash', 'halted', 'skip_validation', 'unchanged_since_pass')
    isolate(monkeypatch, validate, 'bisect_blame', 'sort_failures')
