# codechi:test rit
from unittest.mock import Mock

import pytest


@pytest.mark.parametrize("case,mode,missing_seat", [
    pytest.param("turn-ends-job-open", None, False, id="turn-ends-job-open"),
    pytest.param("queue-read-error", None, False, id="queue-read-error"),
    pytest.param("job-read-error", None, False, id="job-read-error"),
    pytest.param("store-read-error", None, False, id="store-read-error"),
    pytest.param("seat-exits", None, False, id="seat-exits"),
    pytest.param("redeliver-deferred", "defer-second", False, id="redeliver-deferred"),
])
def test_docs_close(docs_dispatch_scenario, monkeypatch, case, mode, missing_seat):
    scenario = docs_dispatch_scenario(case, mode, missing_seat)
    dispatch = scenario.dispatch
    store, rt = dispatch.store, dispatch.rt
    logs, starts, deliveries = dispatch.logs, dispatch.starts, dispatch.deliveries
    reader, done = scenario.reader, scenario.done
    st, status, second = scenario.st, scenario.status, scenario.second
    scenario.check_first_delivery()
    if case == "turn-ends-job-open":
        st["writer"].update(last_mids=[1], awaiting_turn=False)
        for now in (1001.0, 1002.0):
            rt.docs(status, st, now)
            done.assert_not_called()
            assert len(store.rows) == 1 and deliveries == [("writer", [1])]
            assert st["_docs"]["job"]["id"] == 1 and logs == ["docs: job 1 waits for Coord-writer's docs-done"]
        reader.return_value = second
        rt.docs(status, st, 1003.0)
        done.assert_not_called()
        assert len(store.rows) == 2 and deliveries == [("writer", [1]), ("writer", [2])]
        assert "job 2" in store.rows[2]["body"] and st["_docs"]["job"]["id"] == 2
        assert logs == ["docs: job 1 waits for Coord-writer's docs-done"] and "logged" not in st["_docs"]
    if case in ("queue-read-error", "job-read-error", "store-read-error"):
        assert store.rows[1]["state"] == "delivered"
        st["writer"].update(last_mids=[1], awaiting_turn=True)
        rt.docs(status, st, 1000.5)
        assert st["_docs"]["job"]["id"] == 1 and logs == []
        st["writer"]["awaiting_turn"] = False
        reader.return_value = second
        with monkeypatch.context() as patch:
            if case == "queue-read-error":
                reader.side_effect = RuntimeError("queue unreadable")
            elif case == "job-read-error":
                reader.return_value = {"id": 2}
            else:
                patch.setattr(store, "get", Mock(side_effect=RuntimeError("store unreadable")))
            rt.docs(status, st, 1001.0)
            if case == "queue-read-error":
                assert st["_docs"]["job"]["id"] == 1 and deliveries == [("writer", [1])]
                rt.docs(status, st, 1001.5)
                assert len(logs) == 1 and "RuntimeError" in logs[0]
        done.assert_not_called()
        assert len(store.rows) == 1 and deliveries == [("writer", [1])]
        assert st["_docs"]["job"]["id"] == 1
        assert any(("KeyError" if case == "job-read-error" else "RuntimeError") in log for log in logs)
        reader.side_effect = None
        reader.return_value = second
        rt.docs(status, st, 1002.0)
        done.assert_not_called()
        assert len(store.rows) == 2 and deliveries[-1] == ("writer", [2])
        assert "job 2" in store.rows[2]["body"] and st["_docs"]["job"]["id"] == 2
        assert len(logs) == 1
    if case in ("seat-exits", "redeliver-deferred"):
        status["writer"] = "absent"
        dispatch.clock.t = 1001.0
        rt.docs(status, st, dispatch.clock.now())
        assert starts == ["writer"] and len(store.rows) == 1
        done.assert_not_called()
        assert st["_docs"]["job"]["id"] == 1 and logs == ["docs: Coord-writer is away; job 1 waits"]
        status["writer"] = "idle"
        st["writer"].update(first_turn_seen=True, awaiting_turn=False, last_mids=[])
        rt.docs(status, st, 1002.0)
        assert deliveries == [("writer", [1]), ("writer", [1])] and len(store.rows) == 1
        done.assert_not_called()
        assert st["_docs"]["job"]["id"] == 1 and logs == ["docs: Coord-writer is away; job 1 waits"]
        if case == "seat-exits":
            st["writer"]["awaiting_turn"] = False
            rt.docs(status, st, 1003.0)
            done.assert_not_called()
            assert st["_docs"]["job"]["id"] == 1
            assert logs == ["docs: Coord-writer is away; job 1 waits",
                            "docs: job 1 waits for Coord-writer's docs-done"]
        else:
            rt.docs(status, st, 1003.0)
            assert deliveries == [("writer", [1])] * 3 and len(store.rows) == 1
            done.assert_not_called()
            assert logs == ["docs: Coord-writer is away; job 1 waits"]
        reader.return_value = None
        st["writer"]["awaiting_turn"] = False
        rt.docs(status, st, 1004.0)
        done.assert_not_called()
        assert len(store.rows) == 1 and "job" not in st["_docs"] and "logged" not in st["_docs"]
        if case == "seat-exits":
            assert logs == ["docs: Coord-writer is away; job 1 waits",
                            "docs: job 1 waits for Coord-writer's docs-done"]
        else:
            assert logs == ["docs: Coord-writer is away; job 1 waits"]
