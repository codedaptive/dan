from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from codeteam2.scheduler import Runtime, runtime_docs, runtime_tick
from codeteam2.scheduler.constants import START_GRACE_S
from conftest import FakeHerdr, FakeStore, FakeTeam, owned


@pytest.mark.parametrize("case", [
    pytest.param("empty", id="empty-queue"),
    pytest.param("absent", id="start-before-delivery"),
    pytest.param("idle", id="deliver-idle"),
    pytest.param("done", id="deliver-done"),
    pytest.param("working", id="in-flight-working"),
    pytest.param("awaiting", id="in-flight-awaiting-turn"),
    pytest.param("finish", id="finish-and-next"),
    pytest.param("coalesced", id="coalesced"),
    pytest.param("later-mail", id="later-mail"),
    pytest.param("deliver-raises", id="deliver-raises"),
    pytest.param("seat-exits", id="seat-exits"),
    pytest.param("start-claims", id="start-claims"),
    pytest.param("redeliver-deferred", id="redeliver-deferred"),
    pytest.param("error", id="reader-error-recovery"),
    pytest.param("missing-reader", id="missing-reader-recovery"),
    pytest.param("missing-seat", id="missing-seat"),
    pytest.param("cold-start", id="cold-start"),
    pytest.param("put-back", id="put-back"),
    pytest.param("dispatcher-start-claims", id="dispatcher-start-claims"),
    pytest.param("awaiting-other", id="awaiting-other-prompt"),
])
def test_docs_dispatch(tmp_path, monkeypatch, case):
    team = FakeTeam(tmp_path, [] if case == "missing-seat" else ["writer"])
    team.t.m = {"seats": {"docs": "writer"}}
    store, herdr, logs, starts, deliveries = FakeStore(), FakeHerdr({}), [], [], []
    rt = Runtime(team, log=logs.append, herdr=herdr, store=store, transport=object())
    now = 1000.0

    def start(s, st, resume=False):
        starts.append(s.key)
        mids = [row["id"] for row in store.pending(s.key)]
        for mid in mids:
            store.mark(mid, "delivered")
        st.setdefault(s.key, {}).update(starting_at=now, first_turn_seen=False, awaiting_turn=False,
                                       last_mids=[], startup_mids=mids)
        return True

    rt.start = start

    def deliver(s, mids, st):
        mids = [mids] if isinstance(mids, int) else list(mids)
        if case in ("start-claims", "dispatcher-start-claims") and not deliveries and store.rows[1]["state"] == "queued":
            return
        deliveries.append((s.key, mids))
        if case == "deliver-raises" and len(deliveries) == 1:
            raise RuntimeError("delivery broken")
        if case == "redeliver-deferred" and len(deliveries) == 2:
            return
        for mid in mids:
            store.mark(mid, "delivered")
        st[s.key].update(last_mids=mids, awaiting_turn=True)

    rt.deliver = deliver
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
    with monkeypatch.context() as mp:
        mp.setattr(runtime_docs, "load_docs_queue", load)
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
            now = 1001.0
            status["writer"] = "absent"
            rt.docs(status, st, now)
            assert starts == ["writer"] and st["writer"]["startup_mids"] == [1]
            assert store.rows[1]["state"] == "delivered"
            status["writer"] = "working"
            st["writer"].update(startup_mids=[], first_turn_seen=True, awaiting_turn=False)
            rt.docs(status, st, 1002.0)
            status["writer"] = "idle"
            reader.return_value = None
            rt.docs(status, st, 1003.0)
            done.assert_called_once_with(team.t.root, 1)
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
            done.assert_called_once_with(team.t.root, 1)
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
            done.assert_called_once_with(team.t.root, 1)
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
            done.assert_called_once_with(team.t.root, 1)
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
                reader.return_value = None
                st["writer"]["awaiting_turn"] = False
                rt.docs(status, st, 1001.0)
                done.assert_called_once_with(team.t.root, 3)
                assert len(store.rows) == 1 and deliveries == [("writer", [1])]
            if case == "later-mail":
                reader.return_value = second
                st["writer"].update(last_mids=[99], awaiting_turn=True)
                rt.docs(status, st, 1001.0)
                done.assert_not_called()
                assert len(store.rows) == 1
                st["writer"]["awaiting_turn"] = False
                rt.docs(status, st, 1002.0)
                done.assert_called_once_with(team.t.root, 1)
                assert len(store.rows) == 2 and deliveries == [("writer", [1]), ("writer", [2])]
                assert "job 2" in store.rows[2]["body"]
            if case in ("seat-exits", "redeliver-deferred"):
                status["writer"] = "absent"
                now = 1001.0
                rt.docs(status, st, now)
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
                done.assert_called_once_with(team.t.root, 1)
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
                    done.assert_called_once_with(team.t.root, 1)
                    assert len(store.rows) == 2 and deliveries == [("writer", [1]), ("writer", [2])]
                    assert all(token in store.rows[2]["body"] for token in ("job 2", "def456", "gamma", "c.py"))
                else:
                    done.assert_not_called()
                    assert len(store.rows) == 1 and deliveries == [("writer", [1])]



@pytest.mark.parametrize("mode", [
    pytest.param("up", id="dispatch"),
    pytest.param("down", id="team-down"),
    pytest.param("halted", id="team-halted"),
])
def test_tick_docs_dispatch(tmp_path, monkeypatch, mode):
    team = FakeTeam(tmp_path, ["writer"])
    team.t.m = {"seats": {"docs": "writer"}}
    team.halted = lambda: mode == "halted"
    if mode == "down":
        (tmp_path / "down").touch()
    herdr, store = FakeHerdr({"writer": "idle"}), FakeStore()
    herdr.screen = "❯ "
    herdr.births["writer"] = 1000.0
    team.state = {"writer": {"first_turn_seen": True}}
    owned(herdr, team.state, "writer")
    rt = Runtime(team, log=[].append, herdr=herdr, store=store)
    rt.workspace = lambda create=True: "w1"
    monkeypatch.setattr(runtime_tick, "plan", lambda *a, **kw: [])
    job_row = {"id": 1, "squash": "abc123", "requests": ["alpha"], "files": ["a.py"]}
    job = {**job_row, "squash": ["abc123"], "jobs": [job_row]}
    reader = Mock(return_value=job)
    with monkeypatch.context() as mp:
        mp.setattr(runtime_docs, "load_docs_queue", Mock(return_value=SimpleNamespace(docs_next=reader, docs_done=Mock())))
        rt.tick()
        if mode == "up":
            reader.assert_called_with(team.t.root)
            assert len(store.rows) == 1
            row = store.rows[1]
            assert row["target"] == "writer" and row["state"] == "delivered"
            assert all(token in row["body"] for token in ("job 1", "abc123", "alpha", "a.py"))
            assert len(herdr.prompts) == 1 and herdr.prompts[0][0] == "writer"
        else:
            reader.assert_not_called()
            assert store.rows == {} and herdr.prompts == []


@pytest.mark.parametrize("present", [pytest.param(True, id="loads"), pytest.param(False, id="missing-file")])
def test_load_docs_queue(tmp_path, monkeypatch, present):
    from codeteam2.scheduler import load_docs_queue as loader
    monkeypatch.setattr(loader, "CT_HOME", tmp_path)
    if present:
        (tmp_path / "bin" / "land_v55").mkdir(parents=True)
        (tmp_path / "bin" / "land_v55" / "docs_queue.py").write_text("def docs_next(root):\n    return 'stub'\n")
        assert loader.load_docs_queue().docs_next(tmp_path) == "stub"
    else:
        with pytest.raises(FileNotFoundError):
            loader.load_docs_queue()
