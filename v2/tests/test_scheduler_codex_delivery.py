import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.model.errors import Refused
from dan.scheduler.runtime_start import _claim_start
from dan.testing import scheduler as loop
from dan.testing.scheduler_panes import FakeHerdr
from dan.testing.scheduler_put_seat import put_seat
from dan.testing.scheduler_team import FakeTeam
from loop_support import SCREEN_EMPTY, make_runtime


@pytest.mark.parametrize("harness,thread,refused,path", [
    pytest.param("codex", "current", False, "codex queue", id="codex-queue"),
    pytest.param("codex", "current", True, "hc", id="codex-fallback"),
    pytest.param("codex", "missing", False, None, id="codex-thread-missing"),
    pytest.param("codex", "stale", False, None, id="codex-thread-before-start"),
    pytest.param(None, "missing", False, None, id="default-claude"),
])
def test_deliver_codex_path(tmp_path, harness, thread, refused, path):
    team = FakeTeam(tmp_path, ["a"])
    seat = team.session("a")
    if harness:
        seat.harness = harness
    session_dir = tmp_path / "session-a"
    team.ports.seats.launch_target = Mock(return_value=SimpleNamespace(session_dir=session_dir))
    team.ports.files = loop.files
    panes = FakeHerdr({seat.agent: "idle"})
    panes.screen = SCREEN_EMPTY
    panes.births[seat.agent] = 1000.0
    transport = Mock()
    transport.deliver.return_value = True
    transport.queue.return_value = True
    if refused:
        transport.queue.side_effect = Refused("queue-refused")
    store, logs = loop.FakeStore(), []
    rt = make_runtime(team, log=logs.append, herdr=panes, store=store, transport=transport)
    address = put_seat(rt, seat, "a")
    rt.terminals.report(address, "idle")
    if thread != "missing":
        rt.files.ensure_folder(session_dir)
        rt.files.write(session_dir / ".thread.json", json.dumps({
            "thread_id": "thread-123", "rollout": "/rollouts/123.jsonl",
        }))
    mid = store.add("general", "Orc", "REQUEST", seat.display, seat.key, "check this work")
    st = team.load_state()
    st[seat.key]["deliveries"] = [{"mid": mid, "address": address, "attempt": 1}]
    if thread != "missing":
        mtime = rt.files.info(session_dir / ".thread.json").mtime
        st[seat.key]["starting_at"] = mtime - 1 if thread == "current" else mtime + 1
    rt.deliver(seat, [mid], st)

    waiting = harness == "codex" and thread != "current"
    assert store.get(mid)["state"] == ("queued" if waiting else "delivered")
    expected = {"mid": mid, "address": address, "attempt": 1 if waiting else 2}
    if path is not None:
        expected["path"] = path
    assert st[seat.key]["deliveries"] == [expected]
    if harness == "codex" and thread == "current":
        transport.queue.assert_called_once()
        thread_id, text = transport.queue.call_args.args
        assert thread_id == "thread-123"
        assert text.startswith(f"[codeteam] #{mid} REQUEST from Orc to {seat.display}:\ncheck this work")
    else:
        transport.queue.assert_not_called()
    if waiting or path == "codex queue":
        transport.deliver.assert_not_called()
    else:
        transport.deliver.assert_called_once()
        agent, text = transport.deliver.call_args.args
        assert agent == seat.agent
        assert text.startswith(f"[codeteam] #{mid} REQUEST from Orc to {seat.display}:\ncheck this work")
    faults = [line for line in logs if line.startswith("fault:")]
    assert len(faults) == int(refused)
    if refused:
        assert "queue-refused" in faults[0]
        assert "hc" in faults[0]


@pytest.mark.parametrize("harness", [
    pytest.param("codex", id="codex"),
    pytest.param(None, id="default-claude"),
])
def test_start_first_prompt_mail(tmp_path, harness):
    team = FakeTeam(tmp_path, ["a"])
    store = loop.FakeStore()
    rt = make_runtime(team, log=[].append, store=store)
    mid = store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first prompt work")
    fresh = {}
    kwargs = {"harness": harness} if harness else {}
    _, mail = _claim_start(rt, "a", fresh, None, **kwargs)

    if harness == "codex":
        assert store.get(mid)["state"] == "queued"
        assert team.load_state()["a"]["startup_mids"] == []
        assert mail == []
    else:
        assert store.get(mid)["state"] == "delivered"
        assert team.load_state()["a"]["startup_mids"] == [mid]
        assert [message["id"] for message in mail] == [mid]
        assert mail[0]["body"] == "first prompt work"
