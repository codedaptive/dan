# codechi:test zit
"""Repo test selection and the queue-run pass over an in-memory team."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.landing.queue import plan
from dan.landing.recheck import advance
from dan.testing.landing_queue import queue_ports
from landing_cases import assert_slot_command
from test_land_repo_tests import _bind_zone_tool


@pytest.fixture
def team():
    root = Path("/team")
    return SimpleNamespace(m={}, dir=root, c=lambda key, default: default)


@pytest.mark.parametrize("folder,names,reached,group,expected", [
    pytest.param("tests/integration", ["test_a.py", "test_b.py"], ["tests/integration/test_a.py"], "integration", [
        ("integration tests (tests/integration)", "zone-tool job submit --class land --wait 0 --key 'repo tests/integration test-group=integration only=test_a.py' -- sh -c 'rc=0; python3 -m pytest -q tests/integration/test_a.py || rc=1; exit $rc'")
    ], id="narrowed-key"),
    pytest.param("suite", ["test_a.py", "test_c.py", "sub/test_b.py"], ["suite/test_a.py", "suite/test_c.py"], "unit", [
        ("unit tests (suite)", "zone-tool job submit --class land --wait 0 --key 'repo suite test-group=unit only=test_a.py,test_c.py' -- sh -c 'rc=0; python3 -m pytest -q suite/test_a.py suite/test_c.py || rc=1; exit $rc'")
    ], id="top-reached-drops-unreached-nested"),
    pytest.param("suite", ["test_a.py", "test_c.py", "sub/test_b.py"], ["suite/test_a.py"], "unit", [
        ("unit tests (suite)", "zone-tool job submit --class land --wait 0 --key 'repo suite test-group=unit only=test_a.py' -- sh -c 'rc=0; python3 -m pytest -q suite/test_a.py || rc=1; exit $rc'")
    ], id="narrowed-top-level"),
    pytest.param("tests/integration", ["test_a.py", "test_b.py"], ["tests/integration/test_a.py"], "unit", [], id="narrowed-other-group"),
    pytest.param("suite", ["test_a.py", "integration/test_i.py"], ["suite/test_a.py"], "unit", [
        ("unit tests (suite)", "zone-tool job submit --class land --wait 0 --key 'repo suite test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q suite/test_a.py || rc=1; exit $rc'")
    ], id="all-reached-group-drops-nested"),
    pytest.param("suite", ["sub/test_b.py"], ["suite/sub/test_b.py"], "unit", [
        ("unit tests (suite)", "zone-tool job submit --class land --wait 0 --key 'repo suite test-group=unit' -- sh -c 'rc=0; python3 -m pytest -q suite || rc=1; exit $rc'")
    ], id="nested-only-reached"),
    pytest.param("suite", ["test_a.py", "sub/test_b.py"], ["suite/sub/test_b.py"], "unit", [
        ("unit tests (suite)", "zone-tool job submit --class land --wait 0 --key 'repo suite test-group=unit only=sub/test_b.py' -- sh -c 'rc=0; python3 -m pytest -q suite/sub/test_b.py || rc=1; exit $rc'")
    ], id="top-unreached-nested-reached"),
])
def test_narrowed_scripts_have_distinct_record_key(folder, names, reached, group, expected):
    ports = queue_ports(Path("/tree") / folder)
    _bind_zone_tool(ports)
    for name in names:
        ports.files.ensure_folder((Path("/tree") / folder / name).parent)
        ports.files.write_text(Path("/tree") / folder / name, "")
    ports.reaching_tests = lambda *_: reached
    ports.here = Path("/tools")
    got = plan.repo_test_steps("/tree", folder, group, "land", "zone-tool", files=["src/a.py"], ports=ports)
    assert [name for name, _ in got] == [name for name, _ in expected]
    for (_, command), (_, original) in zip(got, expected):
        assert_slot_command(command, ports.here / "codeteam-slot", original, "land")


@pytest.mark.parametrize("error", [SystemExit(1), OSError("disk")])
def test_maintenance_isolates_hourly_failures(team, error, monkeypatch, capsys):
    ports = queue_ports()
    ports.clock.sleep(3601)
    for name in ("finish_ended_folders", "sweep_cache_shells"):
        monkeypatch.setattr(advance, name, Mock())
    monkeypatch.setattr(advance, "clean_idle", Mock(side_effect=error))
    clean = advance.queue_maintenance(team, False, 0, ports=ports)
    assert clean == ports.clock.now()
    assert f"clean_idle: {type(error).__name__}" in capsys.readouterr().err
    advance.finish_ended_folders.assert_called_once()
    advance.queue_maintenance(team, False, clean, ports=ports)
    advance.clean_idle.assert_called_once()


@pytest.mark.parametrize("gates", [True, False])
def test_zone_retry_runs_before_lock_only_when_gates_are_open(team, monkeypatch, gates):
    ports = queue_ports(team.dir)
    ports.retry_gates_open = Mock(return_value=gates)

    def move(t):
        token = ports.files.lock(t.dir / "lock", timeout=0)
        assert token is not None
        ports.files.unlock(token)

    def hold(p, t):
        assert ports.files.lock(t.dir / "lock", timeout=0) is None

    ports.retry_zone_moves = Mock(side_effect=move)
    guard = Mock(side_effect=hold)
    monkeypatch.setattr(advance, "positions_hold", guard)
    advance.advance_moves(team, ports=ports)
    assert ports.retry_zone_moves.called == gates
    guard.assert_called_once_with(ports, team)
