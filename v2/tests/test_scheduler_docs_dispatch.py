# codechi:test zut
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.model.scheduler import START_GRACE_S
from dan.scheduler import runtime_tick

from loop_support import starts_turns


@pytest.mark.parametrize("case,mode,missing_seat", [
    pytest.param("empty", None, False, id="empty-queue"),
    pytest.param("absent", None, False, id="start-before-delivery"),
    pytest.param("idle", None, False, id="deliver-idle"),
    pytest.param("done", None, False, id="deliver-done"),
    pytest.param("working", None, False, id="in-flight-working"),
    pytest.param("awaiting", None, False, id="in-flight-awaiting-turn"),
    pytest.param("finish", None, False, id="finish-and-next"),
    pytest.param("turn-ends-job-open", None, False, id="turn-ends-job-open"),
    pytest.param("queue-read-error", None, False, id="queue-read-error"),
    pytest.param("job-read-error", None, False, id="job-read-error"),
    pytest.param("store-read-error", None, False, id="store-read-error"),
    pytest.param("coalesced", None, False, id="coalesced"),
    pytest.param("later-mail", None, False, id="later-mail"),
    pytest.param("deliver-raises", "raise-first", False, id="deliver-raises"),
    pytest.param("seat-exits", None, False, id="seat-exits"),
    pytest.param("start-claims", "claim-skip", False, id="start-claims"),
    pytest.param("redeliver-deferred", "defer-second", False, id="redeliver-deferred"),
    pytest.param("error", None, False, id="reader-error-recovery"),
    pytest.param("missing-reader", None, False, id="missing-reader-recovery"),
    pytest.param("missing-seat", None, True, id="missing-seat"),
    pytest.param("cold-start", None, False, id="cold-start"),
    pytest.param("put-back", None, False, id="put-back"),
    pytest.param("dispatcher-start-claims", "claim-skip", False, id="dispatcher-start-claims"),
    pytest.param("awaiting-other", None, False, id="awaiting-other-prompt"),
])
def test_docs_dispatch(docs_dispatch, monkeypatch, case, mode, missing_seat):
    dispatch = docs_dispatch(mode, missing_seat=missing_seat)
    store, rt = dispatch.store, dispatch.rt
    logs, starts, deliveries = dispatch.logs, dispatch.starts, dispatch.deliveries
    first_row = {"id": 1, "squash": "abc123", "requests": ["alpha", "beta"], "files": ["a.py", "b.py"]}
    second_row = {"id": 2, "squash": "def456", "requests": ["gamma"], "files": ["c.py"]}
    first = {**first_row, "squash": ["abc123"], "jobs": [first_row]}
    second = {**second_row, "squash": ["def456"], "jobs": [second_row]}
    if case == "coalesced":
        first_row = {"id": 1, "squash": "abc123", "requests": ["alpha"], "files": ["a.py"]}
        second_row = {"id": 3, "squash": "def456", "requests": ["beta"], "files": ["a.py"]}
        first = {"id": 3, "squash": ["abc123", "def456"], "requests": ["alpha", "beta"],
                 "files": ["a.py"], "jobs": [first_row, second_row]}
    reader = Mock(return_value=None if case == "empty" else first)
    done = Mock()
    load = Mock(return_value=SimpleNamespace(docs_next=reader, docs_done=done))
    if case == "error":
        reader.side_effect = RuntimeError("reader broken")
    if case == "missing-reader":
        load.side_effect = FileNotFoundError("reader missing")
    st = {"writer": {"first_turn_seen": True, "awaiting_turn": case == "awaiting-other"}}
    status = {"writer": "absent" if case in ("absent", "cold-start") else "done" if case == "done" else "idle"}
    rt.ports = replace(rt.ports, docs_queue=load)
    rt.docs(status, st, 1000.0)
    if case in ("error", "missing-reader", "missing-seat"):
        rt.docs(status, st, 1001.0)
        assert len(logs) == 1
        if case == "missing-reader":
            assert "FileNotFoundError" in logs[0]
        assert starts == [] and deliveries == [] and store.rows == {}
        if case != "missing-seat":
            reader.side_effect = None
            load.side_effect = None
            rt.docs(status, st, 1002.0)
            assert len(store.rows) == 1 and len(deliveries) == 1
    elif case in ("empty", "absent"):
        assert starts == (["writer"] if case == "absent" else [])
        assert store.rows == {} and deliveries == []
        if case == "absent":
            status["writer"] = "idle"
            st["writer"]["first_turn_seen"] = True
            rt.docs(status, st, 1001.0)
            assert len(store.rows) == 1 and deliveries == [("writer", [1])]
            rt.docs(status, st, 1002.0)
            assert len(store.rows) == 1 and deliveries == [("writer", [1])]
            done.assert_not_called()
    elif case == "cold-start":
        assert starts == ["writer"] and store.rows == {}
        status["writer"] = "idle"
        st["writer"]["state_since"] = 1000.0
        rt.docs(status, st, 1020.0)
        assert store.rows == {} and deliveries == []
        rt.docs(status, st, 1000.0 + START_GRACE_S)
        assert len(store.rows) == 1 and store.rows[1]["state"] == "delivered"
        assert deliveries == [("writer", [1])]
    elif case == "awaiting-other":
        assert store.rows == {} and deliveries == []
        st["writer"]["awaiting_turn"] = False
        rt.docs(status, st, 1001.0)
        assert len(store.rows) == 1 and deliveries == [("writer", [1])]
    elif case == "dispatcher-start-claims":
        assert store.rows[1]["state"] == "queued" and deliveries == []
        dispatch.clock.t = 1001.0
        status["writer"] = "absent"
        rt.docs(status, st, dispatch.clock.now())
        assert starts == ["writer"] and st["writer"]["startup_mids"] == [1]
        assert store.rows[1]["state"] == "delivered"
        status["writer"] = "working"
        st["writer"].update(startup_mids=[], first_turn_seen=True, awaiting_turn=False)
        rt.docs(status, st, 1002.0)
        status["writer"] = "idle"
        reader.return_value = None
        rt.docs(status, st, 1003.0)
        done.assert_not_called()
        assert deliveries == [] and len(store.rows) == 1
    elif case == "put-back":
        store.mark(1, "queued")
        st["writer"]["awaiting_turn"] = False
        rt.docs(status, st, 1001.0)
        done.assert_not_called()
        assert len(store.rows) == 1 and deliveries == [("writer", [1])]
        store.mark(1, "delivered")
        st["writer"].update(last_mids=[1], awaiting_turn=True)
        rt.docs(status, st, 1002.0)
        st["writer"]["awaiting_turn"] = False
        reader.return_value = None
        rt.docs(status, st, 1003.0)
        done.assert_not_called()
    elif case == "deliver-raises":
        assert len(store.rows) == 1 and store.rows[1]["state"] == "queued"
        assert deliveries == [("writer", [1])] and any("delivery broken" in log for log in logs)
        rt.docs(status, st, 1001.0)
        assert len(store.rows) == 1 and deliveries == [("writer", [1])]
        done.assert_not_called()
        store.mark(1, "delivered")
        st["writer"].update(last_mids=[1], awaiting_turn=True)
        rt.docs(status, st, 1002.0)
        done.assert_not_called()
        reader.return_value = second
        st["writer"]["awaiting_turn"] = False
        rt.docs(status, st, 1003.0)
        done.assert_not_called()
        assert len(store.rows) == 2 and deliveries[-1] == ("writer", [2])
        assert "job 2" in store.rows[2]["body"]
    elif case == "start-claims":
        assert len(store.rows) == 1 and store.rows[1]["state"] == "queued" and deliveries == []
        status["writer"] = "absent"
        store.mark(1, "delivered")
        st["writer"].update(startup_mids=[1], last_mids=[], first_turn_seen=False,
                            awaiting_turn=False, starting_at=1001.0)
        rt.docs(status, st, 1001.0)
        done.assert_not_called()
        status["writer"] = "idle"
        st["writer"].update(first_turn_seen=True, startup_mids=[])
        reader.return_value = None
        rt.docs(status, st, 1002.0)
        assert deliveries == [] and len(store.rows) == 1
        done.assert_not_called()
    else:
        assert starts == [] and len(store.rows) == 1
        row = store.rows[1]
        assert row["target"] == "writer"
        tokens = ("job 3", "abc123", "def456", "alpha", "beta", "a.py") if case == "coalesced" else (
            "job 1", "abc123", "alpha", "beta", "a.py", "b.py")
        assert all(token in row["body"] for token in tokens)
        assert deliveries == [("writer", [1])]
        done.assert_not_called()
        if case == "coalesced":
            st["writer"].update(last_mids=[1], awaiting_turn=False)
            rt.docs(status, st, 1001.0)
            done.assert_not_called()
            assert len(store.rows) == 1 and deliveries == [("writer", [1])]
            reader.return_value = None
            rt.docs(status, st, 1002.0)
            done.assert_not_called()
            assert len(store.rows) == 1 and deliveries == [("writer", [1])]
            status["writer"] = "absent"
            rt.docs(status, st, 1003.0)
            assert starts == []
        if case == "turn-ends-job-open":
            st["writer"].update(last_mids=[1], awaiting_turn=False)
            for now in (1001.0, 1002.0):
                rt.docs(status, st, now)
                done.assert_not_called()
                assert len(store.rows) == 1 and deliveries == [("writer", [1])]
            reader.return_value = second
            rt.docs(status, st, 1003.0)
            done.assert_not_called()
            assert len(store.rows) == 2 and deliveries == [("writer", [1]), ("writer", [2])]
            assert "job 2" in store.rows[2]["body"]
        if case in ("queue-read-error", "job-read-error", "store-read-error"):
            assert store.rows[1]["state"] == "delivered"
            st["writer"].update(last_mids=[1], awaiting_turn=False)
            reader.return_value = second
            with monkeypatch.context() as patch:
                if case == "queue-read-error":
                    reader.side_effect = RuntimeError("queue unreadable")
                elif case == "job-read-error":
                    reader.return_value = {"id": 2}
                else:
                    patch.setattr(store, "get", Mock(side_effect=RuntimeError("store unreadable")))
                rt.docs(status, st, 1001.0)
            done.assert_not_called()
            assert len(store.rows) == 1 and deliveries == [("writer", [1])]
            assert st["_docs"]["job"]["id"] == 1
            assert any(("KeyError" if case == "job-read-error" else "RuntimeError") in log for log in logs)
            reader.side_effect = None
            reader.return_value = second
            rt.docs(status, st, 1002.0)
            done.assert_not_called()
            assert len(store.rows) == 2 and deliveries[-1] == ("writer", [2])
            assert "job 2" in store.rows[2]["body"]
        if case == "later-mail":
            reader.return_value = second
            st["writer"].update(last_mids=[99], awaiting_turn=True)
            rt.docs(status, st, 1001.0)
            done.assert_not_called()
            assert len(store.rows) == 1
            st["writer"]["awaiting_turn"] = False
            rt.docs(status, st, 1002.0)
            done.assert_not_called()
            assert len(store.rows) == 2 and deliveries == [("writer", [1]), ("writer", [2])]
            assert "job 2" in store.rows[2]["body"]
        if case in ("seat-exits", "redeliver-deferred"):
            status["writer"] = "absent"
            dispatch.clock.t = 1001.0
            rt.docs(status, st, dispatch.clock.now())
            assert starts == ["writer"] and len(store.rows) == 1
            done.assert_not_called()
            status["writer"] = "idle"
            st["writer"].update(first_turn_seen=True, awaiting_turn=False, last_mids=[])
            rt.docs(status, st, 1002.0)
            assert deliveries == [("writer", [1]), ("writer", [1])] and len(store.rows) == 1
            done.assert_not_called()
            reader.return_value = None
            if case == "redeliver-deferred":
                rt.docs(status, st, 1003.0)
                assert deliveries == [("writer", [1])] * 3 and len(store.rows) == 1
                done.assert_not_called()
            st["writer"]["awaiting_turn"] = False
            rt.docs(status, st, 1004.0)
            done.assert_not_called()
            assert len(store.rows) == 1
        if case in ("working", "awaiting", "finish"):
            reader.return_value = second
            status["writer"] = "working" if case == "working" else "idle"
            if case == "working":
                st["writer"]["awaiting_turn"] = False
            if case == "finish":
                st["writer"].update(last_mids=[1], awaiting_turn=False)
            rt.docs(status, st, 1001.0)
            if case == "finish":
                done.assert_not_called()
                assert len(store.rows) == 2 and deliveries == [("writer", [1]), ("writer", [2])]
                assert all(token in store.rows[2]["body"] for token in ("job 2", "def456", "gamma", "c.py"))
            else:
                done.assert_not_called()
                assert len(store.rows) == 1 and deliveries == [("writer", [1])]


@pytest.mark.parametrize("mode,halted", [
    pytest.param("up", False, id="dispatch"),
    pytest.param("down", False, id="team-down"),
    pytest.param("halted", True, id="team-halted"),
])
def test_tick_docs_dispatch(docs_dispatch, tmp_path, monkeypatch, mode, halted):
    dispatch = docs_dispatch(real=True, halted=halted)
    team, store = dispatch.team, dispatch.store
    sent = starts_turns(dispatch.rt.terminals)
    if mode == "down":
        dispatch.rt.files.write(tmp_path / "down", "")
    monkeypatch.setattr(runtime_tick, "plan", lambda *a, **kw: [])
    job_row = {"id": 1, "squash": "abc123", "requests": ["alpha"], "files": ["a.py"]}
    job = {**job_row, "squash": ["abc123"], "jobs": [job_row]}
    reader = Mock(return_value=job)
    dispatch.rt.ports = replace(dispatch.rt.ports, docs_queue=Mock(return_value=SimpleNamespace(docs_next=reader, docs_done=Mock())))
    dispatch.rt.tick()
    if mode == "up":
        reader.assert_called_with(team.t.root)
        assert len(store.rows) == 1
        row = store.rows[1]
        assert row["target"] == "writer" and row["state"] == "delivered"
        assert all(token in row["body"] for token in ("job 1", "abc123", "alpha", "a.py"))
        assert [address for address, _ in sent] == [team.state["writer"]["address"]]
    else:
        reader.assert_not_called()
        assert store.rows == {} and sent == []
