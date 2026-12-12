from types import SimpleNamespace
from unittest.mock import Mock

from codeteam2.scheduler import runtime_docs


def test_docs_fix_job_dispatch(docs_dispatch, monkeypatch):
    dispatch = docs_dispatch()
    store, rt = dispatch.store, dispatch.rt
    row = {"id": 4, "kind": "fix", "commit": "9f8e7d6c", "report": "/tmp/team/land/docs-review/4.md"}
    reader = Mock(return_value={**row, "squash": [], "requests": [], "files": [], "jobs": [row]})
    done = Mock()
    monkeypatch.setattr(runtime_docs, "load_docs_queue", Mock(return_value=SimpleNamespace(docs_next=reader, docs_done=done)))
    status = {"writer": "idle"}
    st = {"writer": {"first_turn_seen": True, "awaiting_turn": False}}
    rt.docs(status, st, 1000.0)
    assert len(store.rows) == 1
    assert store.rows[1]["target"] == "writer" and store.rows[1]["kind"] == "REQUEST"
    assert "docs fix job 4" in store.rows[1]["body"]
    assert "9f8e7d6c" in store.rows[1]["body"]
    assert "/tmp/team/land/docs-review/4.md" in store.rows[1]["body"]
    assert dispatch.deliveries == [("writer", [1])]
    done.assert_not_called()
    reader.return_value = None
    st["writer"]["awaiting_turn"] = False
    rt.docs(status, st, 1001.0)
    done.assert_called_once_with(dispatch.team.t.root, 4)
    assert len(store.rows) == 1
