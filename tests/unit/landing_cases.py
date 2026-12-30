"""Landing pytest fixtures shared by the unit and integration tests."""
import sys
from contextlib import contextmanager, nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.ccjin import FakeJin
from dan.fakes.clock import FakeClock
from dan.fakes.index_backup import MemoryBackup
from dan.fakes.proc import FakeProc
from dan.fakes.tool_command import FakeToolCommand
from dan.landing.land_files import INTEGRATION_FOLDER, LANDING_FILE, POSITIONS_FILE
from dan.landing.publication import gate
from dan.model.errors import JjError
from dan.model.process import Result
from dan.paths.patterns import path_matches
from dan.paths.sparse import uncovered_paths
from dan.testing.landing_folders import folder_case
from dan.testing.landing_open_orders import MemoryOpenOrders


@pytest.fixture
def landing_case():
    from dan.fakes.team import RequestTeam

    ports = folder_case()
    return ports, RequestTeam(ports)


@pytest.fixture
def finished():
    """Returns a function that builds a finished-process result (returncode 0, empty stdout and stderr by default)."""
    def build(returncode=0, stdout="", stderr=""):
        return SimpleNamespace(returncode=returncode, stdout=stdout, stderr=stderr)
    return build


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
    ports = SimpleNamespace(
        emit=print, stderr=lambda: sys.stderr, environment=dict, files=shared_files,
        clock=clock,
        proc=proc,
        run_tool=FakeToolCommand(proc),
        backup=MemoryBackup(shared_files),
        workflow=workflow,
        git_history=SimpleNamespace(sparse_paths=lambda repo: (".",)),
        output=print,
        error=lambda line: print(line, file=sys.stderr),
        die=_die,
        jj_failures=_failures,
        CCTING_DB="tessera.db",
        in_scope=lambda path, entry: entry in (".", "") or path_matches(path, entry),
        zone_coordinator=lambda team, zone: team.c("orchestrator", "orc") if zone == "orc" else "Coord-" + zone,
        slow_tests_path=lambda team: team.dir / "slow-tests.json",
        runs_ccjin=lambda team: False,
        finding_receipt=lambda team, args: {},
        FindingsLock=lambda team: nullcontext(),
        require_v55=Mock(),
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
    ports.open_orders = MemoryOpenOrders(ports)
    return ports


def _rev_parse(call):
    assert call.argv[1:4] == ("rev-parse", "-q", "--verify"), call.argv
    return 0, Result(0, call.argv[4].removesuffix("^{commit}").encode() + b"\n")


@pytest.fixture
def base_red_case(landing_case, monkeypatch):
    ports, team = landing_case
    team.m = {"base": "main", "land": {"jin": 2, "seed_index": False}, "env": {"TMPDIR": "/tmp"}}
    team.zones = {"app": ["tests/app"]}
    team.lab = False
    ports.output = print
    ports.error = print
    ports.here = Path("/bin")
    ports.files.ensure_folder(team.repo / ".git")
    team.save_record(team.dir / "ccwuji-setup.json", {})
    ports.proc.programs["git"] = _rev_parse
    ports.history_git = lambda args, folder: SimpleNamespace(stdout="")
    monkeypatch.setattr("dan.landing.landing.require_intact.still_landed", lambda p, t, record: record)
    ports.jin = FakeJin(ports.clock, {})
    ports.jin.files = {"tests/app/test_red.py": "base-content"}
    ports.jin.results = {
        ("tests/app/test_red.py::test_base_red", (("tests/app/test_red.py", "base-content"),)):
            ("base-result", "fail", 0),
    }
    git, repo = ports.git_history, str(team.repo)
    git.init(repo)
    git.working(repo).files["tests/app/test_red.py"] = b"base-content"
    git.stage(repo)
    base = git.commit(repo, "base")
    folder = team.root / INTEGRATION_FOLDER
    ports.files.ensure_folder(folder)
    git.add_worktree(repo, str(folder), base, branch=team.integration)
    git.working(str(folder)).files["tests/app/test_red.py"] = b"landing-content"
    git.stage(str(folder))
    tip = git.commit(str(folder), "landing")
    ports.history.wuji.trees[tip] = {}
    monkeypatch.setattr(gate, "integration_tip", lambda *_: tip)
    ports.history.reset_integration = Mock(return_value=base)
    ports.history.publish = Mock(side_effect=RuntimeError("publish reached"))
    rec = {"change_id": "A", "zone": "app", "commit": "squash", "base": base,
           "position": tip, "result_ids": ["landing-result"], "changed": []}
    team.save_record(team.dir / LANDING_FILE, rec)
    team.save_record(team.dir / POSITIONS_FILE, {"refs": {"refs/heads/main": base,
                                                           "refs/heads/integration": tip}})
    ports.files.ensure_folder(team.dir / "approvals")
    team.save_record(team.dir / "approvals/squash.json", {"commit_id": "squash", "zone": "app"})
    return ports, team, rec, folder
