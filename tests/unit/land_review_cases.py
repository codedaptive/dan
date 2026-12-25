"""In-memory collaborators for one landing action. Unspecified calls must be supplied by the case."""

import sys
from contextlib import contextmanager, nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.index_backup import MemoryBackup
from dan.fakes.proc import FakeProc
from dan.fakes.tool_command import FakeToolCommand
from dan.landing.shared.seat_recipient import seat_recipient
from dan.model.errors import JjError
from dan.paths.patterns import path_matches
from dan.paths.sparse import uncovered_paths


def _die(message, code=5):
    print(message, file=sys.stderr)
    raise SystemExit(code)


@contextmanager
def _failures(what):
    try:
        yield
    except JjError as error:
        _die(f"{what}: {error}", 1)


@pytest.fixture(name="ports")
def review_ports(shared_files):
    clock = FakeClock()
    proc = FakeProc(clock, files=shared_files)
    workflow = SimpleNamespace(
        uncovered_paths=lambda tree, paths, have, recorded, **kw: uncovered_paths(
            paths, have, set(recorded), set(), **kw
        )
    )
    return SimpleNamespace(
        emit=print, stderr=lambda: sys.stderr, environment=dict, files=shared_files,
        clock=clock,
        proc=proc,
        git_history=SimpleNamespace(tree=lambda repo, revision, **kw: {}),
        run_tool=FakeToolCommand(proc),
        backup=MemoryBackup(shared_files),
        workflow=workflow,
        output=print,
        error=lambda line: print(line, file=sys.stderr),
        die=_die,
        jj_failures=_failures,
        CCTING_DB="tessera.db",
        in_scope=lambda path, entry: entry in (".", "") or path_matches(path, entry),
        zone_coordinator=lambda team, zone: seat_recipient(team.m, "orc") if zone == "orc" else "Coord-" + zone,
        slow_tests_path=lambda team: team.dir / "slow-tests.json",
        runs_ccjin=lambda team: False,
        finding_receipt=lambda team, args: {},
        FindingsLock=lambda team: nullcontext(),
        require_landing=Mock(),
        tier_host=lambda tier: tier.get("shell"),
        stage6_passed=lambda rows, commit: any(row["commit"] == commit and row["result"] == "pass" for row in rows),
        **{
            name: Mock(name=name, side_effect=AssertionError(f"unexpected {name}"))
            for name in (
                "git",
                "now",
                "owners",
                "ra",
                "save_approval",
                "find_finding",
                "load_slow_tests",
                "load_findings",
                "save_findings",
                "save_record",
                "check_at",
                "validation_rows",
                "validation_zone",
                "reach",
                "reaching_tests",
                "agree_finding",
                "update_finding",
                "close_slow_followups",
                "layer_violations",
                "zone_folder_paths",
                "local_load",
                "ssh",
            )
        },
    )


def verdict(world, result):
    try:
        world.entry.cmd_land_verdict(
            world.team, SimpleNamespace(change="fullchange", verdict=result, failure=["a.py:1 bad"])
        )
    except SystemExit as exc:
        return exc.code
    return 0


def land_change(world):
    try:
        world.entry.cmd_land_change(world.team, SimpleNamespace(change="fullchange"))
    except SystemExit as exc:
        return exc.code
    return 0


def accept(world):
    world.entry.cmd_accept_positions(world.team, SimpleNamespace())
