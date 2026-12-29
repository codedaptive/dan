"""Compose the port contract suites from statically imported pytest fixtures."""
# ruff: noqa: F401
from collections import Counter
from collections.abc import Callable

import pytest

from dan.model.decision import Decision
from dan.contracts.program.git_seed import git_seed
from dan.contracts.program.test_agy import agy_probe
from dan.contracts.program.test_grok import grok_probe
from dan.contracts.program.test_ccjin import project, scripted_jin, unrecorded_project
from dan.contracts.program.test_clock import clock
from dan.contracts.program.test_codex_queue import codex_queue
from dan.contracts.program.test_codex_seats import codex_seats
from dan.contracts.program.test_continue_ports import continue_ports_arguments, continue_team
from dan.contracts.program.test_fault_log import fault_log
from dan.contracts.program.test_files import (
    files,
    folder_link,
    make_link,
    marker,
    record_folder,
    record_link,
    wait_clock,
)
from dan.contracts.program.test_files_resolve import link_tree
from dan.contracts.program.test_git import committed_seed, empty_repository, history_calls, repository
from dan.contracts.program.test_git_detach import working_file
from dan.contracts.program.test_git_remote_deadline import slow_git
from dan.contracts.program.test_index_backup import database
from dan.contracts.program.test_kernel32 import console_group, opened, seam
from dan.contracts.program.test_landing_docs import landing_docs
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
from dan.contracts.program.test_memory_check import memory_check
from dan.contracts.program.test_memory_config_refusals import refusal_leg
from dan.contracts.program.test_net import endpoint, transport
from dan.contracts.program.test_no_folder import folder, no_folder_git, no_folder_wuji
from dan.contracts.program.test_panes import (
    agent,
    cold_session,
    foreground,
    herdr,
    herdr_command,
    listed_windows,
    no_launcher,
    offline,
    pane,
    plugin_command,
    terminal,
    windows,
)
from dan.contracts.program.test_patrol import evidence
from dan.contracts.program.linux_births import linux_births
from dan.contracts.program.test_proc import console_adapter, mac_births, priority_processes, processes
from dan.contracts.program.test_promotion import promotion_case, promotion_policy
from dan.contracts.program.test_seat_record import seat_record
from dan.contracts.program.test_session import command, owned
from dan.contracts.program.test_team import sessions
from dan.contracts.program.test_team_memory import (
    blank_who, failing_retire_memory, other_memory, raw_handoff_memory, store_state, stray_memory, team_memory,
)
from dan.contracts.program.test_team_memory_scopes import (
    central_memory, other_team_access, other_team_central, other_team_repo, repo_memory, scope_stores,
)
from dan.contracts.program.hc_broken import hc_broken
from dan.contracts.program.hc_stop import hc_stop
from dan.contracts.program.hc_terminals import hc_core, hc_floor, hc_live, hc_lost, hc_memory, hc_spawn
from dan.contracts.program.test_tool_command import tool_command
from dan.contracts.program.test_transport import seat_transport
from dan.contracts.program.test_wuji import (
    advance_origin, approved, approved_seed, configured_seed, request_seed, wuji_seed,
    break_zone_folder,
    broken_wuji,
    busy_folder,
    configured,
    guard_repo,
    history,
    hold_land,
    hold_zone,
    stale_request,
)
from dan.contracts.program.test_wuji_checked_out import base_checked_out
from dan.contracts.program.test_wuji_evidence import evidence_commit
from dan.contracts.program.test_zone import rules


@pytest.fixture
def assert_decisions() -> Callable[[list[Decision], list[Decision]], None]:
    def check(actual: list[Decision], expected: list[Decision]) -> None:
        assert Counter(actual) == Counter(expected)
        dates = [decision.date for decision in actual]
        assert dates == sorted(dates, reverse=True)
        for subject in {decision.subject for decision in expected}:
            assert [d for d in actual if d.subject == subject] == [
                d for d in expected if d.subject == subject
            ]

    return check
