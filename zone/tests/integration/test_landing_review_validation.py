# codechi:test zit
"""Validation chooses the requested jobs and uses the team's validation environment."""
import hashlib
import json
import os
import shlex
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from dan.landing.review import validation
from dan.landing.validation.remote_check import REMOTE_CHECK
from dan.testing.landing_jobs import isolate
from dan.testing.landing_queue import queue_ports
from dan.testing.landing_review import review_case


@pytest.mark.parametrize('env,expected', [
    pytest.param({}, """/opt/homebrew/bin/python3 -c runner 3 '[["suite/a.py", ["/opt/homebrew/bin/python3", "suite/a.py"]], ["suite/run.sh", ["sh", "suite/run.sh"]], ["suite/test_one.py", ["/opt/homebrew/bin/python3", "-m", "pytest", "-q", "suite/test_one.py"]]]'""", id='default'),
    pytest.param({'ZONE_PYTHON': '/opt/lab py/bin/python3'}, """'/opt/lab py/bin/python3' -c runner 3 '[["suite/a.py", ["/opt/lab py/bin/python3", "suite/a.py"]], ["suite/run.sh", ["sh", "suite/run.sh"]], ["suite/test_one.py", ["/opt/lab py/bin/python3", "-m", "pytest", "-q", "suite/test_one.py"]]]'""", id='python-path-with-space'),
])
def test_folder_at_once(env, expected):
    tree = Path('/tree')
    ports = queue_ports(tree / 'suite')
    ports.runner = 'runner'
    ports.parallelism = 3
    ports.bin_dir = Path('/bin')
    ports.environment = lambda: env
    for name in ('a.py', 'run.sh', 'test_one.py'):
        ports.files.write_text(tree / 'suite' / name, '')
    steps = validation.folder_at_once(tree, 'suite', 'integration', ports=ports)
    assert len(steps) == 1
    assert steps[0][0] == 'integration tests (suite)'
    assert shlex.split(steps[0][1]) == [
        'CODETEAM_TEST_GROUP=integration', 'GROUP=integration', '/bin/zone-tool', 'test',
        '--key', 'validate suite test-group=integration', '--', 'sh', '-c', expected,
    ]


@pytest.mark.parametrize('only,expected,code,has_steps', [
    (['integration tests (tests/integration)'], [('integration tests (tests/integration)', 'run-integration')], 0, True),
    (['validation tests (tests/validation)'], [('validation tests (tests/validation)', 'run-validation')], 0, True),
    (['missing'], None, 1, True),
    (None, [('integration tests (tests/integration)', 'run-integration'),
            ('validation tests (tests/validation)', 'run-validation')], 0, True),
    pytest.param(None, None, 8, False, id='nothing-selected'),
])
def test_validate_suite_selection_and_environment(shared_files, only, expected, code, has_steps):
    team, ports = review_case(shared_files)
    ports.cwd = lambda: team.dir
    ports.hang_window = "600"
    ports.team_env = Mock(return_value={"EXISTING": "yes"})
    args = SimpleNamespace(only=only)
    with patch.object(validation, "folder_at_once", side_effect=lambda tree, folder, group, *, ports: [
            (f"{group} tests ({folder})", f"run-{group}")] if has_steps else []), \
            patch.object(validation, "run_with_heartbeat", return_value=True) as run, \
            pytest.raises(SystemExit) as exit:
        validation.cmd_validate_suite(team, args, ports=ports)
    assert exit.value.code == code
    if expected is None:
        run.assert_not_called()
    else:
        assert run.call_args.args[1] == expected
        assert run.call_args.args[2] == {'EXISTING': 'yes'}


def test_heartbeat_lists_only_pending_steps_and_stops(shared_files, capsys, monkeypatch):
    from threading import Event

    team, ports = review_case(shared_files)
    stop = Event()
    steps = [("one", "first"), ("two", "second")]

    def run(tree, jobs, env, on_result):
        ports.clock.sleep(5)
        on_result({"name": "two"})
        ports.clock.sleep(5)
        on_result({"name": "one"})
        ports.clock.sleep(5)
        return False, []

    ports.run_steps = run
    monkeypatch.setattr(validation, "step_lines", lambda result: [result["name"] + " finished"])
    assert not validation.run_with_heartbeat(team.repo, steps, {}, 5, stop, ports=ports)
    assert stop.is_set()
    ports.clock.sleep(5)
    assert capsys.readouterr().out.splitlines() == [
        "waiting: one, two (5 s)", "two finished", "waiting: one (10 s)", "one finished"]


@pytest.mark.parametrize('suite,expected', [
    pytest.param("echo 'validate-suite: nothing selected'; exit 8", 'no checks', id='nothing-selected'),
    pytest.param('exit 1', 'fail', id='failure'),
    pytest.param('exit 0', 'pass', id='success'),
])
def test_land_check_suite_outcome(tmp_path, suite, expected):
    repo = tmp_path / 'repo'
    repo.mkdir()
    home = tmp_path / 'home'
    home.mkdir()
    logs = home / 'devlop' / 'team-demo' / 'creator' / 'land-check-logs'
    env = os.environ | {'HOME': str(home), 'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': os.devnull,
                        'LAND_LOGS': str(logs)}
    subprocess.run(['git', 'init', '-q', str(repo)], env=env, check=True)
    subprocess.run(['git', '-C', str(repo), '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid',
                    'commit', '-q', '--allow-empty', '-m', 'initial'], env=env, check=True)
    fingerprint = hashlib.sha1(b'').hexdigest()[:16]
    completed = subprocess.run(['sh', '-c', REMOTE_CHECK, 'land-check', 'HEAD', suite, 'true', fingerprint],
                               cwd=repo, env=env, text=True, capture_output=True, check=True)
    result = json.loads(completed.stdout.strip().splitlines()[-1])
    assert result['result'] == expected
    assert (logs / 'HEAD.log').is_file() and not (home / 'land-check-logs').exists()
    if expected == 'no checks':
        assert 'nothing selected' in result['detail']


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, validation, 'run_steps', 'team_env')
