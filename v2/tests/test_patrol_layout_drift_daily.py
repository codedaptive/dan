# codechi:test zit
from pathlib import Path

import pytest

from dan.fakes.mailstore import FakeMailStore
from dan.scheduler import runtime_patrol
from dan.team.team import Team
from dan.testing.team import patrol_manifest

from loop_support import make_runtime


LAYOUT = 'top = ["lib"]\n\n[[root]]\npath = "lib/app"\nsources = ["*.py"]\ntests = ["test_*.py"]\n'
EMPTY = "# Layout drift\n\nNo drift.\n"
ONE = "# Layout drift\n\n- notes.txt: untracked in alpha, outside the layout (top); allowed: top: lib\n"
TWO = ("# Layout drift\n\n- extra.txt: untracked in alpha, outside the layout (top); allowed: top: lib\n"
       "- notes.txt: untracked in alpha, outside the layout (top); allowed: top: lib\n")


@pytest.mark.parametrize("ticks", [
    pytest.param([(1_800_000_000, "lib/app/test_main.py", EMPTY, 1_800_000_000, ())], id="inside-layout"),
    pytest.param([(1_800_000_000, "notes.txt", ONE, 1_800_000_000, (1,))], id="untracked-in-lane"),
    pytest.param([(1_800_000_000, "notes.txt", ONE, 1_800_000_000, (1,)),
                  (1_800_086_399, "extra.txt", ONE, 1_800_000_000, (1,))], id="within-one-day"),
    pytest.param([(1_800_000_000, "notes.txt", ONE, 1_800_000_000, (1,)),
                  (1_800_086_400, "extra.txt", TWO, 1_800_086_400, (1, 2))], id="next-day"),
])
def test_layout_drift_patrol(tmp_path, team_inputs, bind_patrol, ticks):
    team = Team(*team_inputs(tmp_path, product="demo", lanes=["alpha"],
                             manifest={"seats": {"orchestrator": "Orc-Test"}},
                             env={"HOME": str(tmp_path)}))
    team.t = patrol_manifest(team)
    team.t.repo = team.data.manifest["repo"]
    team.t.base = team.data.manifest["base"]
    bind_patrol(team)
    store = FakeMailStore(team.ports.clock)
    rt = make_runtime(team, log=[].append, store=store)
    t = rt.ports.ledger.patrol_team(team)
    repo, worktree = Path(t.repo), team.data.root / "zwt" / "alpha"
    report = t.ledger("orc") / "reports" / "layout-drift.md"
    files, git = rt.ports.files, rt.ports.git
    files.ensure_folder(repo)
    files.ensure_folder(worktree)
    files.write_text(repo / "layout.toml", LAYOUT)
    git.init(str(repo))
    git.working(str(repo)).files["lib/app/main.py"] = b"content"
    git.stage(str(repo))
    git.commit(str(repo), "base")
    git.add_worktree(str(repo), str(worktree), t.base, detached=True)

    meta = {}
    for now, added, report_text, last_run, note_lines in ticks:
        git.working(str(worktree)).files[added] = b"content"
        runtime_patrol._layout_drift(rt, meta, now)
        assert files.read_text(report) == report_text
        assert meta["layout_drift_at"] == last_run
        rows = store.pending()
        assert len(rows) == len(note_lines)
        for row, count in zip(rows, note_lines):
            assert (row["channel"], row["sender"], row["kind"], row["recipient"], row["target"], row["ride"]) == (
                "general", "codeteam", "NOTE", "Orc-Test", "orc", True)
            assert row["body"] == f"LAYOUT DRIFT (codeteam, riding along): {count} line(s) in {report}"
