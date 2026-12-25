# codechi:test zit
"""Validation chooses the requested jobs and uses the team's validation environment."""
import json
import shlex
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from dan.landing.review import validation
from dan.testing.landing_jobs import isolate
from dan.testing.landing_review import review_case


def test_folder_at_once_builds_commands_for_test_and_script_names(shared_files):
    team, ports = review_case(shared_files)
    ports.bin_dir = team.dir / "bin"
    ports.runner = "runner"
    ports.parallelism = 2
    folder = "tests/example"
    shared_files.ensure_folder(team.dir / folder)
    for name in ("test_a.py", "b_test.py", "b.py", "run.sh", "conftest.py", "__init__.py"):
        shared_files.write_text(team.dir / folder / name, "")

    steps = validation.folder_at_once(team.dir, folder, "integration", ports=ports)

    assert len(steps) == 1
    name, command = steps[0]
    assert name == "integration tests (tests/example)"
    runs = json.loads(shlex.split(shlex.split(command)[-1])[-1])
    assert runs == [
        ["tests/example/b.py", ["python3", "tests/example/b.py"]],
        ["tests/example/b_test.py", ["python3", "-m", "pytest", "-q", "tests/example/b_test.py"]],
        ["tests/example/run.sh", ["sh", "tests/example/run.sh"]],
        ["tests/example/test_a.py", ["python3", "-m", "pytest", "-q", "tests/example/test_a.py"]],
    ]


@pytest.mark.parametrize('only,expected,code', [
    (['integration tests (tests/integration)'], [('integration tests (tests/integration)', 'run-integration')], 0),
    (['validation tests (tests/validation)'], [('validation tests (tests/validation)', 'run-validation')], 0),
    (['missing'], None, 1),
    (None, [('integration tests (tests/integration)', 'run-integration'),
            ('validation tests (tests/validation)', 'run-validation')], 0),
])
def test_validate_suite_selection_and_environment(shared_files, only, expected, code):
    team, ports = review_case(shared_files)
    ports.cwd = lambda: team.dir
    ports.hang_window = "600"
    ports.team_env = Mock(return_value={"EXISTING": "yes"})
    args = SimpleNamespace(only=only)
    with patch.object(validation, "folder_at_once", side_effect=lambda tree, folder, group, *, ports: [
            (f"{group} tests ({folder})", f"run-{group}")]), \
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


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, validation, 'run_steps', 'team_env')
