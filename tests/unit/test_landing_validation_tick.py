# codechi:test rit
"""Stage 7 skips, load-failure sorting, and rerun inputs."""
import json
import shlex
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
    ports = validation_inputs(halted=lambda _: False, runner_unmoved=lambda *_: False, move_tip=lambda _: None,
                              stage_rows=lambda *_: [], unchanged_since_pass=lambda *_: last_pass)
    team = RequestTeam(ports)
    team.v55 = v55
    with patch.object(runner, 'stage6_target', return_value='C'), patch.object(runner, 'alpha_cfg', return_value=tier), \
            patch.object(runner, 'validation_rows', return_value=[]), patch.object(runner, 'validate_due', return_value=True), \
            patch.object(runner, 'host_reserved', return_value={'by': 'other', 'until': '0'}):
        assert runner.due_validation(ports, team) == expected


@pytest.mark.parametrize('v55', [False, True])
def test_skip_precedes_stage_admission_and_promotes(v55):
    ports = validation_inputs(unchanged_since_pass=lambda *_: 'P')
    team = RequestTeam(ports)
    team.v55 = v55
    row = {'commit': 'C', 'result': 'pass', 'skipped': True, 'last_pass': 'P', 'tests': []}
    ports.skip_validation = Mock(return_value=row)
    with patch.object(runner, 'stage_admit', side_effect=AssertionError('admission called')), \
            patch.object(runner, 'validate_one', side_effect=AssertionError('suite called')), \
            patch.object(runner, 'promote_validated') as promote:
        assert runner.run_validation_tick(ports, team, {'local': True}, 'C') == (row, None)
    promote.assert_called_once_with(ports, team, 'C', row)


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
    team = SimpleNamespace(zones={}, cfg={}, m={})
    tier = {'path': '/fake', 'host': 'fake', 'suite': 'default suite'}
    response = SimpleNamespace(stdout='{"result":"pass"}', stderr='', returncode=0)
    ports = validation_inputs(hang_settings=lambda cfg: {})
    with patch.object(check, 'ssh', return_value=response) as ssh, patch.object(check, 'toolchain_cmd', return_value='fp'), \
            patch.object(check, 'toolchain_fp', return_value='abc'):
        check.run_land_check(ports, team, tier, 'C', 'validation')
        default_cmd = ssh.call_args.args[2]
        check.run_land_check(ports, team, tier, 'C', 'validation', suite='only this', log='a log')
        override_cmd = ssh.call_args.args[2]
    default_words = shlex.split(default_cmd)
    override_words = shlex.split(override_cmd)
    assert default_words.count('codeteam-slot') == override_words.count('codeteam-slot') == 1
    assert default_words[default_words.index('codeteam-slot') - 1] == 'CODETEAM_SLOT_CLASS=full'
    assert override_words[override_words.index('codeteam-slot') - 1] == 'CODETEAM_SLOT_CLASS=full'
    default_child = shlex.split(default_words[default_words.index('codeteam-slot') + 5])
    override_child = shlex.split(override_words[override_words.index('codeteam-slot') + 5])
    assert 'CARGO_INCREMENTAL=0' in default_child and 'CARGO_INCREMENTAL=0' in override_child
    assert not any(word.startswith('LAND_LOG=') for word in default_child)
    assert 'LAND_LOG=a log' in override_child
    assert 'only this' in override_child
    assert 'default suite' not in override_child


def test_check_at_forwards_suite_log_and_positional_group():
    team = SimpleNamespace(repo=Path('/fake/repo'))
    tier = {'host': 'fake', 'path': '/fake/remote'}
    ports = validation_inputs(git=Mock(return_value=SimpleNamespace(returncode=0)), now=lambda: 'now')
    with patch.object(check, 'ensure_land_check', return_value=None), \
            patch.object(check, 'run_land_check', return_value={'result': 'pass'}) as run:
        check.check_at(ports, team, tier, 'C', 'validation', suite='only this', log='special')
    run.assert_called_once_with(ports, team, tier, 'C', 'validation', suite='only this', log='special')


def test_remote_check_uses_distinct_log_before_suite():
    # Only live lines count: a commented-out or dead copy of the assignment must not pass (Kong #7624).
    live = [line.strip() for line in REMOTE_CHECK.splitlines() if line.strip() and not line.strip().startswith('#')]
    assignments = [i for i, line in enumerate(live) if line.startswith('log=')]
    assert [live[i] for i in assignments] == ['log="$HOME/land-check-logs/${LAND_LOG:-$h}.log"']
    suite = next(i for i, line in enumerate(live) if 'sh -c "$suite" > "$log" 2>&1' in line)
    assert assignments[0] < suite
    assert not any('$h.log' in line for line in live)


def test_v54_promotion_accepts_load_row():
    team = SimpleNamespace(v55=False, lab=True, landing='C', repo=Path('/fake'), m={'base': 'main'})
    rows = [{'commit': 'C', 'result': 'pass', 'tests': [{'name': 'a', 'result': 'load'}], 'counted_as_passed': True}]
    ports = validation_inputs(move_tip=lambda _: None, stage_rows=lambda *_: rows, set_inner_commits=lambda _: [],
                              all_findings=lambda _: [], read_landing_rows=lambda _: [], out=lambda *_: 'main')
    with patch.object(promotion, 'validation_rows', return_value=rows), \
            patch.object(promotion, 'ancestry', return_value=lambda a, b: True):
        promotion.check_promotion(ports, team, 'C')
        assert promotion.promotion_target(ports, team) == 'C'


@pytest.mark.parametrize('rows,target,expected', [
    ([{'commit': 'old', 'result': 'unproven'}], 'old', False),
    ([{'commit': 'old', 'result': 'unproven'}], 'new', True),
])
def test_validate_due_unproven(rows, target, expected):
    assert history.validate_due(rows, target, 1000, 60) is expected


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, check, 'git', 'now')
    isolate(monkeypatch, history, 'read_landing_rows')
    isolate(monkeypatch, promotion, 'all_findings', 'git', 'move_tip', 'now', 'out', 'read_landing_rows', 'set_inner_commits')
    isolate(monkeypatch, runner, 'halted', 'move_tip', 'runner_unmoved', 'skip_validation', 'unchanged_since_pass')
    isolate(monkeypatch, validate, 'bisect_blame', 'sort_failures')
