"""The session library and the in-memory ledger observe equivalent lane and process changes."""
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.adapters.patrol import SessionLedger
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.patrol import FakeLedger


@pytest.fixture(params=["session", "memory"])
def evidence(request, tmp_path, monkeypatch):
    team = SimpleNamespace(root=tmp_path, repo=tmp_path / "repo", m={"land": {"enabled": True}},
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
        ledger.helpers[str(first), "42"] = ("dead", "interrupted by the user; last entry user text at 1970-01-01T00:01:00Z",
                                              "1970-01-01T00:01:00Z")
        ledger.helpers[str(second), "42"] = ("quiet", "no entry yet", "")
        ledger.waiting["z"] = {"build"}
        ledger.held.add(tree)
        ledger.activity[tree] = 100
        ledger.local.append("feature")
        return ledger, team, tree, ledger.occupied.add

    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[4] / "v2"))
    from codeteam2.program import v1

    other = team.lane_dir("other")
    other.mkdir(parents=True)
    (other / ".ledger.md").write_text("".join(" · ".join(row) + "\n" for row in rows))
    for session in (first, second):
        folder = session.with_suffix("") / "subagents"
        folder.mkdir(parents=True)
        (folder / "agent-42.jsonl").write_text(
            '{"type":"user","message":{"content":"[Request interrupted by user]"},"timestamp":"1970-01-01T00:01:00Z"}'
            if session == first else "")
    tree.mkdir(parents=True)
    for path in trees:
        path.mkdir(parents=True)
    (lane / ".ledger.md").write_text("header\nq · queued · -\n")
    (lane / "awaits.txt").write_text("build\n")
    (tmp_path / "land/wo").mkdir(parents=True)
    (tmp_path / "land/wo/q.json").write_text('{"held":true}')
    occupied = set()

    def run(argv, **kwargs):
        if argv == ["lsof", "-a", "-d", "cwd", "-Fn"]:
            return SimpleNamespace(stdout="".join(f"n{p}\n" for p in occupied))
        assert argv[:3] == ["git", "-C", str(tree)]
        return SimpleNamespace(stdout="100\n" if argv[3] == "log" else "")

    monkeypatch.setattr(v1, "_CWDS", None)
    monkeypatch.setattr(v1, "subprocess", SimpleNamespace(run=run))
    monkeypatch.setattr(v1, "branch_leftovers", lambda team, snapshot: (["feature"], [], [], 1, 0, 0))
    return SessionLedger(v1), team, tree, occupied.add
