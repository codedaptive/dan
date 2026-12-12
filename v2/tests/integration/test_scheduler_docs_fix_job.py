from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from codeteam2 import scheduler
from codeteam2.scheduler import Runtime, runtime_docs
from conftest import Clock, FakeHerdr, FakeStore, FakeTeam, SCREEN_EMPTY, integration_module, owned


pytestmark = integration_module


def _build(tmp_path, monkeypatch):
    team = FakeTeam(tmp_path, ["writer"])
    team.t.m = {"seats": {"docs": "writer"}}
    team.session("writer").kind = "staff"
    herdr = FakeHerdr({"writer": "absent"})
    herdr.screen = SCREEN_EMPTY
    clock = Clock()
    monkeypatch.setattr(scheduler, "ts", clock.now)
    rt = Runtime(team, log=print, herdr=herdr, store=FakeStore())
    return rt, team, herdr, clock


def test_docs_fix_job_dispatch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    rt, team, herdr, clock = _build(tmp_path, monkeypatch)
    row = {"id": 4, "kind": "fix", "commit": "9f8e7d6c", "report": "/tmp/team/land/docs-review/4.md"}
    reader = Mock(return_value={**row, "squash": [], "requests": [], "files": [], "jobs": [row]})
    done = Mock()
    queue = SimpleNamespace(docs_next=reader, docs_done=done)
    monkeypatch.setattr(runtime_docs, "load_docs_queue", Mock(return_value=queue))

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
    st["writer"]["awaiting_turn"] = False
    clock.sleep(1)
    rt.docs(herdr.status, st, clock.now())
    done.assert_called_once_with(team.t.root, 4)
    assert len(rt.store.rows) == 1
    assert len(herdr.prompts) == 1
