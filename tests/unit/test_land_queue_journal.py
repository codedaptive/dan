# codechi:test zit
"""Queue and Stage 5 state on the shared files and clock fakes."""
import json
from functools import partial
from itertools import count
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.failures.parse_fault_line import parse_fault_line
from dan.integration.itest_lock import itest_lock
from dan.integration.recheck_at import recheck_at
from dan.landing.queue.commands import cmd_land_next
from dan.landing.queue.entries import entries, prune_entry
from dan.landing.recheck.journal import (
    _mark_recheck_done_unlocked,
    read_recheck,
)
from dan.landing.recheck.results import CheckoutFailed
from dan.landing.recheck.runner import cmd_recheck_run, recheck_one, run_recheck_tick
from dan.landing.review.findings import all_findings, save_findings
from dan.model.process import Result
from dan.paths.fault_log import fault_log_path
from landing_cases import ScriptedJin
from dan.landing.queue import commands as queue_commands
from dan.landing.queue import entries as queue_entries
from dan.landing.recheck import runner as recheck_runner
from dan.testing.landing_jobs import isolate
from dan.testing.landing_queue import queue_ports

ROOT = Path("/land")
ROW = {"time": "t", "M": "cccccccccccc", "wo": "three", "zones": ["A", "B", "C"], "overlapping": []}


@pytest.fixture
def team():
    return SimpleNamespace(m={}, dir=ROOT, notify=Mock(), log=Mock(), v55=True, c=lambda key, default: default,
                           wo_file=lambda w: ROOT / "wo" / f"{w}.json")


@pytest.fixture
def ports():
    return queue_ports(ROOT / "queue", ROOT / "wo")


def test_runner_contention(team, ports, capsys):
    lock = ROOT / "recheck-run.lock"
    held = ports.files.lock(lock)
    ready = Mock(side_effect=AssertionError)
    ports.line_buffered_stdout = Mock()
    ports.recheck_ready = ready
    ports.runner_restart = Mock(side_effect=AssertionError)
    ports.run_recheck_tick = Mock()
    cmd_recheck_run(team, SimpleNamespace(once=True), ports=ports)
    assert capsys.readouterr().out == "a recheck runner is already running\n"
    assert ports.clock.monotonic() == 0
    assert ports.files.lock(lock, timeout=0) is None
    ports.files.unlock(held)


def test_runner_releases_after_error_and_polls_once(team, ports):
    with pytest.raises(RuntimeError, match="stop"):
        ports.line_buffered_stdout = Mock()
        ports.recheck_ready = Mock(side_effect=[None, RuntimeError('stop')])
        ports.runner_restart = lambda *_: False
        ports.run_recheck_tick = Mock(side_effect=AssertionError)
        cmd_recheck_run(team, SimpleNamespace(once=False), ports=ports)
    assert ports.clock.monotonic() == 15
    token = ports.files.lock(ROOT / "recheck-run.lock", timeout=0)
    assert token is not None
    ports.files.unlock(token)


def test_completion_preserves_bad_and_appended_rows(team, ports):
    journal = ROOT / "recheck.jsonl"
    read = partial(read_recheck, ports=ports)
    assert read(team) == []
    ports.files.write_text(journal, 'oops\n{"wo":"one"}\n')
    index = read(team).index({"wo": "one"})
    ports.files.append(journal, '{"wo":"two"}\n')
    _mark_recheck_done_unlocked(team, index, 'now', ports=ports)
    assert read(team) == [{"bad": "oops", "done": "unreadable"}, {"wo": "one", "done": "now"}, {"wo": "two"}]
    assert not ports.files.exists(ROOT / ".recheck.jsonl.tmp")


def run_one(team, ports, checkout, result, complete):
    read = partial(read_recheck, ports=ports)
    ports.itest_lock = partial(itest_lock, files=ports.files)
    ports.recheck_at = recheck_at
    ports.itest_checkout = checkout
    ports.recheck_result = result
    ports.recheck_slow_report = Mock()
    ports.now = lambda: 'finished'
    ports.complete_recheck = complete
    ports.apply_recheck_findings = Mock()
    ports.compile_step_owner = lambda t, fn: fn
    ports.landed_rec = Mock()
    ports.step_owner = Mock()
    ports.validation_zone = Mock()
    return recheck_one(team, read(team), ports=ports)


def test_checkout_and_result_hold_the_itest_lock(team, ports):
    ports.files.write_text(ROOT / "recheck.jsonl", json.dumps(ROW) + "\n")
    checks = []

    def checkout(*args):
        checks.append(ports.files.lock(ROOT / "itest.lock", timeout=0) is None)
        return ROOT / "itest"

    def result(*args):
        checks.append(ports.files.lock(ROOT / "itest.lock", timeout=0) is None)
        return ROW | {"time": "finished", "tests": []}

    complete = Mock()
    run_one(team, ports, checkout, result, complete)
    assert checks == [True, True]
    complete.assert_called_once_with(team, ROW, "finished", result_ids=None)
    token = ports.files.lock(ROOT / "itest.lock", timeout=0)
    assert token is not None
    ports.files.unlock(token)


def test_checkout_notice_and_result_only_once(team, ports):
    ports.files.write_text(ROOT / "recheck.jsonl", json.dumps(ROW) + "\n")
    checkout = Mock(side_effect=CheckoutFailed(ROW["M"], "bad checkout"))
    for _ in range(2):
        result = run_one(team, ports, checkout, Mock(side_effect=AssertionError), Mock(side_effect=AssertionError))
        assert result["checkout"] == "failed"
    assert checkout.call_count == 2
    team.notify.assert_called_once()
    assert read_recheck(team, ports=ports) == [ROW | {"checkout_failed": "finished"}]
    assert ports.files.read_text(ROOT / "integration-results.jsonl") == json.dumps(result) + "\n"


def test_land_next_newest_first(team, ports):
    for name in ("a", "b"):
        path = ROOT / "queue" / f"{name}.json"
        ports.files.write_text(path, "{}")
        ports.files.write_text(team.wo_file(name), "{}")
        ports.entry_path = lambda *_: path
        ports.die = Mock(side_effect=AssertionError)
        ports.moved_line = Mock(side_effect=AssertionError)
        cmd_land_next(team, SimpleNamespace(wo=name), ports=ports)
        ports.clock.sleep(1)
    assert [p.name for p in entries(team, ports=ports)] == ["0-9999999899000-b.json", "0-9999999900000-a.json"]


def test_prune_bad_and_landed(team, ports):
    path = ROOT / "queue/entry.json"
    ports.now = lambda: "now"
    ports.files.write_text(path, "oops")
    assert prune_entry(team, path, ports=ports) == []
    assert ports.files.read_text(ROOT / "queue-stale/entry.json") == "oops"
    team.notify.assert_called_once()
    ports.files.write_text(path, '{"wos":["a"]}')
    ports.files.write_text(ROOT / "wo/a.landed.json", "{}")
    assert prune_entry(team, path, ports=ports) == []
    assert not ports.files.exists(path)
    team.log.assert_called_once()
    team.notify.assert_called_once()


@pytest.fixture(autouse=True)
def isolate_jobs(monkeypatch):
    isolate(monkeypatch, queue_commands, 'die', 'entry_path')
    isolate(monkeypatch, queue_entries, 'now')
    isolate(monkeypatch, recheck_runner, 'apply_recheck_findings', 'compile_step_owner', 'complete_recheck', 'itest_checkout', 'landed_rec', 'now', 'recheck_ready', 'recheck_result', 'run_recheck_tick', 'runner_restart', 'step_owner', 'validation_zone')


@pytest.mark.parametrize("move", [False, True])
def test_finding_error_keeps_only_move_pending(team, ports, monkeypatch, move):
    row = ROW | {"move": move}
    ports.files.write_text(ROOT / "recheck.jsonl", json.dumps(row) + "\n")
    complete = Mock()
    monkeypatch.setattr(recheck_runner, "apply_recheck_findings", Mock(side_effect=OSError("full")))
    result = run_one(team, ports, Mock(return_value=ROOT / "itest"),
                     Mock(return_value=row | {"time": "finished", "tests": []}), complete)
    assert json.loads(ports.files.read_text(ROOT / "integration-results.jsonl")) == result
    assert complete.called != move
    assert team.log.call_args.args[0]["recheck_findings_error"] == "OSError: full"


@pytest.mark.parametrize("exit_code,remaining,tests", [
    pytest.param(3, 0, [], id="jin-refused"),
    pytest.param(1, 1, [{"test": "suite", "result_id": "r1", "outcome": "fail",
                         "answered": False, "disputed": False}], id="jin-incomplete-failure"),
])
def test_run_recheck_tick_unproven_stays_pending(team, ports, exit_code, remaining, tests):
    team.m = {"land": {"jin": 2}, "env": {"TMPDIR": "/tmp"}}
    team.root = Path("/team")
    team.repo = Path("/repo")
    team.manifest = team.root / "team.toml"
    team.zones = {}
    ports.here = Path("/bin")
    ports.itest_lock = partial(itest_lock, files=ports.files)
    ports.recheck_at = recheck_at
    ports.buildq_dir = lambda: ROOT / "queue"
    ports.pid = 42
    ports.stage_sequence = count()
    ports.files.ensure_folder(ROOT / "itest")
    ports.files.ensure_folder(ROOT / "findings")
    ports.proc.programs["git"] = lambda invocation: (0, Result(0))
    proof = {"exit": exit_code, "inventory": len(tests), "answered": 0, "ran": len(tests),
             "remaining": remaining, "tests": tests, "refusal": None, "findings": [], "feedback": []}
    ports.jin = ScriptedJin(ports.clock, [proof, proof])
    prove = ports.jin.prove

    def delayed_prove(*args, **kwargs):
        ports.clock.sleep(120)
        return prove(*args, **kwargs)

    ports.jin.prove = delayed_prove
    finding = {"id": "existing#1", "state": "open", "by": "recheck", "kind": "test",
               "test": "compile batch (tool unavailable)", "Ms": ["old"]}
    save_findings(team, "existing", [finding], ports=ports)
    rows = [ROW, ROW | {"wo": "four"}]
    journal = ROOT / "recheck.jsonl"
    ports.files.write_text(journal, "".join(json.dumps(row) + "\n" for row in rows))

    answers = [run_recheck_tick(team, read_recheck(team, ports=ports), ports=ports) for _ in range(2)]
    assert answers == [None, None]
    assert read_recheck(team, ports=ports) == [row | {"unproven": 2} for row in rows]
    assert len(ports.jin.calls) == 2
    assert recheck_runner.recheck_ready(team, ports=ports) is None
    assert len(ports.jin.calls) == 2
    newer = ROW | {"wo": "five", "M": "dddddddddddd"}
    ports.files.append(journal, json.dumps(newer) + "\n")
    ready = recheck_runner.recheck_ready(team, ports=ports)
    assert ready is not None and newer in ready
    assert len(ports.jin.calls) == 2
    assert list(all_findings(team, ports=ports)) == [finding]
    assert not ports.files.exists(ROOT / "integration-results.jsonl")
    notes = [call.args for call in team.notify.call_args_list if call.args[:2] == ("creator", "NOTE")]
    assert len(notes) == 1
    path = fault_log_path(ports.files.expanduser("~", strict=True))
    assert ports.files.exists(path)
    lines = ports.files.read_text(path).splitlines()
    assert len(lines) == 1
    fault = parse_fault_line(lines[0])
    assert fault is not None and fault.tool == "ccjin"
    assert fault.minutes_lost == 2.0


@pytest.mark.parametrize("halted", [True, False])
def test_halted_and_empty_runners_leave_pending_rows_untouched(team, ports, monkeypatch, halted):
    ports.line_buffered_stdout = Mock()
    ports.runner_restart = Mock(return_value=False)
    ports.run_recheck_tick = Mock(side_effect=AssertionError)
    monkeypatch.setattr(recheck_runner, "halted", Mock(return_value=halted))
    monkeypatch.setattr(recheck_runner, "runner_unmoved", Mock(return_value=False))
    if halted:
        ports.files.write_text(ROOT / "recheck.jsonl", json.dumps(ROW) + "\n")
    cmd_recheck_run(team, SimpleNamespace(once=True), ports=ports)
    assert read_recheck(team, ports=ports) == ([ROW] if halted else [])
    assert ports.clock.now() == 100
