# codechi:test validation
import math
import time
from unittest.mock import Mock
from uuid import uuid4

import pytest

from dan.adapters.files import LocalFiles
from dan.adapters.moot.moot_url import MOOT_URL
from dan.adapters.team_memory_files import TeamMemoryFiles
from dan.adapters.team_memory_moot import MootTeamMemory
from dan.contracts.validation.bound_net import BoundNet
from dan.contracts.validation.moot_server import moot_server  # noqa: F401
from dan.contracts.validation.moot_url import moot_url  # noqa: F401
from dan.model.errors import NetworkError
from dan.model.handoff import Handoff
from dan.model.team_memory_error import TeamMemoryError
from dan.testing import scheduler as loop
from dan.testing.scheduler import COMPACT
from dan.testing.scheduler_idle_clear import idle_scenario
from dan.testing.scheduler_idle_transcript import write_transcript
from dan.testing.scheduler_put_seat import put_seat
from dan.timefmt.stamp import Stamp, stamp

from loop_support import make_runtime, starts_turns


@pytest.mark.parametrize("case,expected", [
    pytest.param("verified", ["/clear", "/seat-resume a"], id="verified-handoff"),
    pytest.param("failed-save", COMPACT[1:], id="failed-save-protected"),
])
def test_idle_clear_moot(tmp_path, monkeypatch, moot_server, moot_url, case, expected):
    assert moot_url != MOOT_URL
    team, rt, _, store, logs, path = idle_scenario(tmp_path, monkeypatch, make_runtime)
    name, product = f"dan-idle-{uuid4().hex}", f"p{uuid4().hex}"
    questions = TeamMemoryFiles(LocalFiles(), tmp_path)
    team.memory = MootTeamMemory(BoundNet(moot_server), name, product, questions, url=moot_url)
    team.session("a").kind = "staff"
    if case == "failed-save":
        team.memory.write_handoff(Handoff("a", stamp(time.time(), Stamp.UTC), "older handoff"))
        assert team.memory.handoff("a") is not None
    now = time.time()
    monkeypatch.setattr(loop.clock, "now", lambda: now + 60)
    write_transcript(path, 50_000, now=now)
    put_seat(rt, team.session("a"), "a")
    sent = starts_turns(rt.terminals)
    sessions = {s.key: s for s in team.sessions()}
    status = {"a": "idle", "other": "working"}
    assert rt.idle_clear(status, {}, team.state, now, set(), sessions) == ["a"]
    rows = store.pending(held=True)
    assert [row["body"] for row in rows] == ["/refocus", "/start-clean a"]
    assert rt.ports.net.requests == []
    for row in rows:
        store.mark(row["id"], "delivered")
    logs.clear()
    if case == "verified":
        time.sleep(max(0, math.ceil(now) - time.time()))
        team.memory.write_handoff(Handoff("a", stamp(time.time(), Stamp.UTC), "handoff"))
    else:
        unavailable = Mock()
        unavailable.post.side_effect = NetworkError("unavailable")
        failed = MootTeamMemory(BoundNet(moot_server, unavailable), name, product, questions, url=moot_url)
        with pytest.raises(TeamMemoryError):
            failed.write_handoff(Handoff("a", stamp(time.time(), Stamp.UTC), "handoff"))
    write_transcript(path, 50_000, ended=True, now=now)
    assert rt.idle_clear(status, {}, team.state, time.time(), set(), sessions) == ["a"]
    assert [row["body"] for row in store.pending(held=True)] == expected
    assert sent == []
    assert rt.ports.net.requests == []
    if case == "failed-save":
        assert len(logs) == 1
        assert "handoff not read back" in logs[0] and "compacting instead" in logs[0]
