# codechi:test zit
import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.model.handoff import Handoff
from dan.testing.scheduler import COMPACT
from dan.testing.scheduler_idle_clear import NOW, idle_scenario
from dan.testing.scheduler_idle_transcript import write_transcript
from dan.timefmt.stamp import Stamp, stamp

from loop_support import make_runtime, owned


@pytest.fixture
def scenario(tmp_path, monkeypatch):
    return idle_scenario(tmp_path, monkeypatch, make_runtime)


@pytest.mark.parametrize("case,expected", [
    pytest.param("fresh", ["/clear", "/seat-resume a"], id="fresh"),
    pytest.param("stale", COMPACT[1:], id="stale"),
    pytest.param("missing", COMPACT[1:], id="missing"),
])
def test_idle_clear_files(scenario, tmp_path, case, expected):
    team, rt, herdr, store, logs, path = scenario
    written_at = NOW - 1 if case == "stale" else NOW + 2
    team.memory = TeamMemoryFiles(LocalFiles(), tmp_path, now=lambda: written_at)
    team.session("a").kind = "staff"
    write_transcript(path, 50_000)
    herdr.births["a"] = NOW - 3600
    owned(herdr, team.state, "a")
    sessions = {s.key: s for s in team.sessions()}
    args = ({"a": "idle", "other": "working"}, {}, team.state, NOW, set(), sessions)
    assert rt.idle_clear(*args) == ["a"]
    rows = store.pending(held=True)
    assert [row["body"] for row in rows] == ["/refocus", "/start-clean a"]
    for row in rows:
        store.mark(row["id"], "delivered")
    logs.clear()
    if case != "missing":
        team.memory.write_handoff(Handoff("a", stamp(written_at, Stamp.UTC), "after"))
    write_transcript(path, 50_000, ended=True)
    assert rt.idle_clear(args[0], {}, team.state, NOW + 60, set(), sessions) == ["a"]
    assert [row["body"] for row in store.pending(held=True)] == expected
    assert herdr.prompts == []
    assert rt.ports.net.requests == []
