"""Review team records live on the same fake disk as the queue and finding files."""
import json
import sys
from contextlib import contextmanager, nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.clock import FakeClock
from dan.fakes.index_backup import MemoryBackup
from dan.fakes.proc import FakeProc
from dan.fakes.tool_command import FakeToolCommand
from dan.model.errors import JjError
from dan.paths.patterns import path_matches
from dan.paths.sparse import uncovered_paths
from dan.timefmt.stamp import stamp
from dan.testing.landing_folders import install_make


def review_case(files):
    root = files.home
    for name in ("wo", "reviews", "queue", "findings"):
        files.ensure_folder(root / name)
    cfg = {}

    def wo_file(wo):
        return root / "wo" / f"{wo}.json"

    def save_record(path, row):
        files.write_text(path, json.dumps(row, indent=1) + "\n")

    def die(reason, code=5):
        raise SystemExit(code)

    team = SimpleNamespace(
        dir=root, root=root, repo=root / "repo", manifest=root / "team.toml", cfg=cfg, c=cfg.get,
        m={"assistants": [{"name": "Perkins"}, {"name": "Nagatha"}]}, lab=False, v55=False,
        landing="landing", integration="integration", notify=Mock(), log=Mock(), wo_file=wo_file,
        wo=lambda name: json.loads(files.read_text(wo_file(name))),
        save_wo=lambda rec: save_record(wo_file(rec["wo"]), rec),
    )
    clock = files.clock
    ports = SimpleNamespace(error=lambda text: print(text, file=sys.stderr), emit=print, stderr=lambda: sys.stderr, environment=dict, files=files, clock=clock, proc=FakeProc(clock, files=files),
                            now=lambda: stamp(clock.now()), save_record=save_record, die=die, GATE=3,
                            MADE_BY="Made-By: ccdan land", home=root, pid=101)
    install_make(ports)
    return team, ports


def landing_set_log(members, *, named=True):
    """A three-member landing between two lone landings and a promotion, before or after D368."""
    orders = ["before", *members, "tooling"]
    rows = [{"wos": [wo], "hash": commit, **({"set": members} if named and wo in members else {})}
            for wo, commit in zip(orders, ("f47", "d5e", "e20", "db0", "d15"), strict=True)]
    rows.append({"promote": "f47", "to": "develop"})
    return "".join(json.dumps(row) + "\n" for row in rows)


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
