# codechi:test rit
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.testing import scheduler as loop

from loop_support import (
    SCREEN_EMPTY,
    Clock,
    FakeHerdr,
    FakeStore,
    FakeTeam,
    make_runtime,
    owned,
)


def _build(tmp_path, monkeypatch):
    team = FakeTeam(tmp_path, ["writer"])
    team.t.m = {"seats": {"docs": "writer"}}
    team.session("writer").kind = "staff"
    herdr = FakeHerdr({"writer": "absent"})
    herdr.screen = SCREEN_EMPTY
    clock = Clock()
    monkeypatch.setattr(loop.clock, "now", clock.now)
    rt = make_runtime(team, log=print, herdr=herdr, store=FakeStore())
    return rt, team, herdr, clock


def test_docs_fix_job_dispatch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rt, team, herdr, clock = _build(tmp_path, monkeypatch)
    row = {"id": 4, "kind": "fix", "commit": "9f8e7d6c", "report": "/tmp/team/land/docs-review/4.md"}
    reader = Mock(return_value={**row, "squash": [], "requests": [], "files": [], "jobs": [row]})
    done = Mock()
    queue = SimpleNamespace(docs_next=reader, docs_done=done)
    rt.ports = replace(rt.ports, docs_queue=Mock(return_value=queue))

    st = team.state
    rt.docs(herdr.status, st, clock.now())
    assert [pane for pane, _ in herdr.runs] == ["p-writer"]
    assert not rt.store.rows
    done.assert_not_called()

    owned(herdr, st, "writer")
    herdr.status["writer"] = "idle"
    st["writer"]["first_turn_seen"] = True
    clock.sleep(1)
    rt.docs(herdr.status, st, clock.now())
    message, = rt.store.rows.values()
    assert message["target"] == "writer"
    assert message["kind"] == "REQUEST"
    assert message["state"] == "delivered"
    assert "docs fix job 4" in message["body"]
    assert "9f8e7d6c" in message["body"]
    assert "/tmp/team/land/docs-review/4.md" in message["body"]
    assert [target for target, _ in herdr.prompts] == ["writer"]
    assert message["body"] in herdr.prompts[0][1]
    done.assert_not_called()

    reader.return_value = None
    clock.sleep(1)
    rt.docs(herdr.status, st, clock.now())
    done.assert_not_called()
    assert st["_docs"]["job"]["id"] == 4
    st["writer"]["awaiting_turn"] = False
    clock.sleep(1)
    rt.docs(herdr.status, st, clock.now())
    done.assert_not_called()
    assert "job" not in st["_docs"]
    assert len(rt.store.rows) == 1
    assert len(herdr.prompts) == 1
