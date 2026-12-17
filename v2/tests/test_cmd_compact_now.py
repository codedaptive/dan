# codechi:test rit
"""The CLI queues a tracked pair and never types directly into a pane."""
from types import SimpleNamespace

import pytest

from dan.cli.cmd_compact_now import cmd_compact_now
from dan.fakes.mailstore import FakeMailStore
from dan.model.mail import RUNTIME
from dan.testing import scheduler as loop
from dan.testing.commands import commands
from dan.testing.scheduler import COMPACT
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_team import FakeTeam

from loop_support import make_runtime


@pytest.mark.parametrize("refresh", [True, False])
def test_compact_now_tracks_one_pair(tmp_path, refresh):
    team = FakeTeam(tmp_path, ["a"])
    logs = []
    store = FakeMailStore(loop.clock)
    pane = FakeHerdr({"a": "working"})
    rt = make_runtime(team, log=logs.append, herdr=pane, store=store)
    if refresh:
        mid = store.add("runtime", "codeteam", RUNTIME, "Coord-a", "a", "/refocus")
        team.update_state("a", {"refresh_mids": [mid]})
    for _ in range(2):
        cmd_compact_now(commands(), team, rt, SimpleNamespace(name="a"))
    rows = store.pending("a")
    assert all(r["kind"] == RUNTIME for r in rows)
    assert team.state["a"]["refresh_mids"] == [r["id"] for r in rows]
    assert not pane.prompts
    if refresh:
        assert [r["body"] for r in rows] == ["/refocus"]
    else:
        compact, resume = rows
        assert compact["body"] == COMPACT[2]
        assert resume["body"].startswith("Compaction done.")
        assert "turn end" in logs[0]
    assert "not queued" in logs[1]
