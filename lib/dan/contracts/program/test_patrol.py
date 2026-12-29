# codechi:test zit
"""The session library and the in-memory ledger observe equivalent lane and process changes."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.patrol import SessionLedger
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.patrol import FakeLedger
from dan.model.patrol import BACKUP_PREFIX, BranchLeftovers, LaneStates
from dan.ports.session import SweepState


@pytest.fixture(params=["session", "memory"])
def evidence(request, tmp_path, shared_files):
    team = SimpleNamespace(base="main", lab=False, exchange="exchange", integration="integration",
                           root=tmp_path, repo=tmp_path / "repo", m={"land": {"enabled": True}},
                           mirror_remote="none", heads_remote="none", prefix="lane/",
                           backup_prefix=BACKUP_PREFIX, integration_branch="integration",
                           lane_dir=lambda n: tmp_path / "workcrews" / n,
                           ledger=lambda n: tmp_path / "workcrews" / n)
    tree = tmp_path / "wo/z/q"
    lane = team.lane_dir("z")
    trees = [lane / "requests/agent-choice", tree.parent / "choice", tree.parent / "agent-id",
             team.repo / ".claude/worktrees/agent-store"]
    rows = [["repair", "working", "agent-42"], ["later", "queued", "-"], ["hold", "waits for review", "agent-42"]]
    first = tmp_path / "first.jsonl"
    second = tmp_path / "second.jsonl"
    if request.param == "memory":
        ledger = FakeLedger(FakeFiles(tree, lane, *trees, clock=FakeClock()))
        ledger.rows["z"] = [["q", "queued", "-"]]
        ledger.rows["other"] = rows
        ledger.rows["stage"] = [["s", "lead 42 working", "-"]]
        ledger.rows["dup"] = [["d", "lead 42 working", "agent-42"]]
        ledger.helpers[str(first), "42"] = ("dead", "interrupted by the user; last entry user text at 1970-01-01T00:01:00Z",
                                              "1970-01-01T00:01:00Z")
        ledger.helpers[str(second), "42"] = ("quiet", "no entry yet", "")
        ledger.waiting["z"] = {"build"}
        ledger.held.add(tree)
        ledger.activity[tree] = 100
        ledger.local.append("feature")
        return ledger, team, tree, ledger.occupied.add

    from dan.model.process import Result
    from dan.runtime.session import Session
    from dan.testing.runtime import runtime_ports

    ports = runtime_ports(shared_files)
    other = team.lane_dir("other")
    stage = team.lane_dir("stage")
    dup = team.lane_dir("dup")
    for folder in (other, stage, dup, lane, tree, *trees, tmp_path / "land/wo"):
        shared_files.ensure_folder(folder)
    shared_files.write_text(other / ".ledger.md", "".join(" · ".join(row) + "\n" for row in rows))
    shared_files.write_text(stage / ".ledger.md", "header\ns · lead 42 working · -\n")
    shared_files.write_text(dup / ".ledger.md", "header\nd · lead 42 working · agent-42\n")
    for session in (first, second):
        folder = session.with_suffix("") / "subagents"
        shared_files.ensure_folder(folder)
        shared_files.write_text(folder / "agent-42.jsonl",
            '{"type":"user","message":{"content":"[Request interrupted by user]"},"timestamp":"1970-01-01T00:01:00Z"}'
            if session == first else "")
    shared_files.write_text(lane / ".ledger.md", "header\nq · queued · -\n")
    shared_files.write_text(lane / "awaits.txt", "build\n")
    shared_files.write_text(tmp_path / "land/wo/q.json", '{"held":true}')
    occupied = set()

    def lsof(call):
        assert call.argv[1:] == ("-a", "-d", "cwd", "-Fn")
        return 0, Result(0, "".join(f"n{p}\n" for p in occupied).encode())

    def git(call):
        _, _, folder, verb, *_ = call.argv
        if Path(folder) == tree:
            assert verb in ("log", "status")
            return 0, Result(0, b"100\n" if verb == "log" else b"")
        assert Path(folder) == team.repo and verb in ("worktree", "for-each-ref", "ls-remote")
        return 0, Result(0, b"abc feature\n" if verb == "for-each-ref" else b"")

    ports.proc.programs.update(git=git, lsof=lsof)
    return SessionLedger(Session(ports)), team, tree, occupied.add


@pytest.mark.parametrize(
    ("lane", "found", "expected"),
    [
        pytest.param("stage", True, LaneStates([["s", "lead 42 working", "-"]], ["s"], [], 0, [],
                                             {"s": [("42", "quiet", "no entry yet", "")]}), id="stage-lead-found"),
        pytest.param("stage", False, LaneStates([["s", "lead 42 working", "-"]], [], [], 1, [], {"s": []}),
                     id="stage-lead-not-found"),
        pytest.param("dup", True, LaneStates([["d", "lead 42 working", "agent-42"]], ["d"], [], 0, [],
                                           {"d": [("42", "quiet", "no entry yet", ""), ("42", "quiet", "no entry yet", "")]}),
                     id="tree-and-stage-same-lead"),
    ],
)
def test_lane_states_stage_lead(evidence, lane, found, expected):
    ledger, team, _, _ = evidence
    transcript = str(team.root / "second.jsonl") if found else ""
    assert ledger.lane_states(team, lane, {}, 1000, transcript) == expected


def test_patrol_team_real_session(tmp_path, shared_files):
    from dan.runtime.session import Session
    from dan.testing.runtime import runtime_ports

    shared_files.ensure_folder(tmp_path)
    manifest = tmp_path / "team.toml"
    shared_files.write_text(manifest, f'product = "fixture"\nrepo = "{tmp_path}/repo"\nbase = "main"\nintegration = "int-line"\n')
    session = Session(runtime_ports(shared_files))
    real_team = session.Team(manifest)
    runtime = SimpleNamespace(ports=SimpleNamespace(seats=SimpleNamespace(session=real_team)))
    team = SessionLedger(session).patrol_team(runtime)
    assert team.integration_branch == "int-line"
    assert team.backup_prefix == "refs/backup/"
    assert (team.root, team.repo, team.m) == (real_team.root, real_team.repo, real_team.m)
    assert team.lane_dir("z") == real_team.lane_dir("z")


def test_new_round_clears_git_read_fault():
    state = SweepState(cwds=["/x"], git_read_fault="git read failed")

    class Runtime:
        ports = SimpleNamespace(state=state)

        @property
        def _CWDS(self):
            return self.ports.state.cwds

        @_CWDS.setter
        def _CWDS(self, value):
            self.ports.state.cwds = value

    SessionLedger(Runtime()).begin_round()
    assert state.git_read_fault is None
    assert state.cwds is None


@pytest.mark.parametrize(
    "kind, held",
    [
        pytest.param("session-eight", [], id="session-eight-elements"),
        pytest.param("session-nine", ["refs/backup/wo/a"], id="session-nine-elements"),
        pytest.param("memory-default", [], id="memory-default"),
        pytest.param("memory-held", ["refs/backup/wo/a"], id="memory-held"),
    ],
)
def test_branch_leftovers_held(kind, held):
    if kind.startswith("session"):
        result = (["local"], ["remote"], ["unmirrored"], 1, 2, 3, [], [])
        if kind == "session-nine":
            result += (["refs/backup/wo/a"],)
        ledger = SessionLedger(SimpleNamespace(branch_leftovers=lambda team, snapshot: result))
    else:
        ledger = FakeLedger(FakeFiles(clock=FakeClock()))
        ledger.local = ["local"]
        ledger.remote = ["remote"]
        ledger.unmirrored = ["unmirrored"]
        if kind == "memory-held":
            ledger.held_branches = ["refs/backup/wo/a"]
    assert ledger.branch_leftovers("team", "snapshot") == BranchLeftovers(
        ["local"], ["remote"], ["unmirrored"], held
    )
