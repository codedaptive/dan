"""Compose the port contract suites from statically imported pytest fixtures."""
# ruff: noqa: F401
import json

import pytest

from dan.adapters.wuji import Wuji
from dan.contracts.program.git_seed import git_seed
from dan.contracts.program.test_bounded_lock import lock_clock
from dan.contracts.program.test_ccjin import levels_jin, project, queueless_jin
from dan.contracts.program.test_clock import clock
from dan.contracts.program.test_fault_log import fault_log
from dan.contracts.program.test_files import (
    files,
    folder_link,
    make_link,
    make_special,
    marker,
    record_folder,
    record_link,
    wait_clock,
)
from dan.contracts.program.test_git import committed_seed, empty_repository, history_calls, repository
from dan.contracts.program.test_index_backup import database
from dan.contracts.program.test_launchd import (
    delayed_job,
    domain,
    installable,
    jobs,
    listing,
    retry_job,
    runner_command,
)
from dan.contracts.program.test_mailstore import legacy_store, mail, mailbox, read_only
from dan.contracts.program.test_net import endpoint, transport
from dan.contracts.program.test_panes import (
    agent,
    cold_session,
    foreground,
    herdr,
    herdr_command,
    listed_windows,
    no_launcher,
    offline,
    plugin_command,
    terminal,
    windows,
)
from dan.contracts.program.test_patrol import evidence
from dan.contracts.program.test_proc import mac_births, priority_processes, processes
from dan.contracts.program.test_session import command, owned, terminal_input
from dan.contracts.program.test_team import sessions
from dan.contracts.program.test_tool_command import tool_command
from dan.contracts.program.test_wuji import (
    advance_origin, approved, approved_seed, configured_seed, request_seed, wuji_seed,
    broken_wuji,
    configured,
    guard_repo,
    history,
    hold_join,
    hold_land,
    promotable,
    save_push,
    stale_request,
)
from dan.contracts.program.test_wuji_replace import config_history
from dan.contracts.program.test_zone import rules
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.failures.parse_fault_line import parse_fault_line
from dan.model.process import Result


def _busy_proc(clock, held):
    proc = FakeProc(clock)
    holder = "folders.lock is held by pid 12; nothing ran"

    def attempt(call):
        if clock.monotonic() < held:
            answer = {"ok": False, "verb": "folder widen", "lines": [holder], "outcome": "busy"}
            return 0, Result(4, json.dumps(answer).encode())
        return 0, Result(0, b'{"ok":true}')

    proc.programs["wuji"] = attempt
    return proc, holder


@pytest.fixture
def busy_folder(tmp_path):
    clock = FakeClock()
    proc, holder = _busy_proc(clock, 10)
    return Wuji(proc, FakeFiles(tmp_path, clock=clock), clock, binary="wuji", env={}), tmp_path, holder


@pytest.fixture
def held_busy_folder(tmp_path):
    def build(held):
        clock = FakeClock()
        proc, holder = _busy_proc(clock, held)
        files = FakeFiles(tmp_path, clock=clock)
        fault_log = tmp_path / "fault.log"
        w = Wuji(proc, files, clock, binary="wuji", env={}, fault_log=fault_log)

        def faults():
            return [parse_fault_line(line) for line in files.read_text(fault_log).splitlines()] if files.exists(fault_log) else []

        return w, tmp_path, clock, holder, faults

    return build
