from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from codeteam2 import scheduler
from codeteam2.scheduler import Runtime, runtime_docs_review
from conftest import Clock, FakeHerdr, FakeStore, FakeTeam, SCREEN_EMPTY, integration_module, owned


pytestmark = integration_module


@pytest.mark.parametrize("case,land", [
    pytest.param("one-commit", {"docs_review": True}, id="one-commit"),
    pytest.param("setting-off", {"docs_review": False}, id="setting-off-false"),
    pytest.param("setting-off", {}, id="setting-off-missing"),
    pytest.param("second-waits", {"docs_review": True}, id="second-waits"),
    pytest.param("custom-seat", {"docs_review": True}, id="custom-seat"),
    pytest.param("history-skipped", {"docs_review": True}, id="history-skipped"),
    pytest.param("fix-then-docs", {"docs_review": True}, id="fix-then-docs"),
    pytest.param("fix-last", {"docs_review": True}, id="fix-last"),
    pytest.param("reader-missing", {"docs_review": True}, id="reader-missing"),
])
def test_docs_review(tmp_path, monkeypatch, case, land):
    key = "reviewer-b" if case == "custom-seat" else "docs-review"
    names = ["docs-review", "reviewer-b"] if case == "custom-seat" else ["docs-review"]
    team = FakeTeam(tmp_path, names)
    for name in names:
        team.session(name).kind = "staff"
        team.session(name).display = name
    team.t.m = {"land": land, "seats": {"docs_review": "reviewer-b"} if case == "custom-seat" else {}}
    herdr = FakeHerdr({name: "absent" for name in names})
    herdr.screen = SCREEN_EMPTY
    store, clock, logs = FakeStore(), Clock(), []
    st = team.state = {"_docs": {"sentinel": "untouched"}}
    status = {name: "absent" for name in names}
    rt = Runtime(team, log=logs.append, herdr=herdr, store=store)
    monkeypatch.setattr(scheduler, "ts", clock.now)
    rows = []
    if case in ("setting-off", "reader-missing", "history-skipped"):
        rows.append({"id": 1, "commit": "c0ffee1", "squash": "sq1", "time": "2026-12-01T00:00:00Z"})
    if case == "history-skipped":
        rows.append({"id": 2, "commit": "c0ffee2", "squash": "sq2", "time": "2026-12-02T00:00:00Z"})
    record = Mock()
    queue = SimpleNamespace(
        docs_review_on=lambda m: (m.get("land") or {}).get("docs_review") is True,
        record_docs_review=record,
    )
    if case != "reader-missing":
        queue.docs_landed = Mock(return_value=rows)
    monkeypatch.setattr(runtime_docs_review, "load_docs_queue", Mock(return_value=queue))

    for _ in range(2):
        rt.docs_review(status, st, clock.now())
        clock.t += 1
    if case in ("setting-off", "reader-missing"):
        assert herdr.runs == []
        assert herdr.prompts == []
        assert store.rows == {}
        record.assert_not_called()
        if case == "reader-missing":
            assert len(logs) == 1
        return

    if case == "history-skipped":
        assert herdr.runs == []
        assert herdr.prompts == [] and store.rows == {}
        record.assert_not_called()
        status["docs-review"] = "idle"
        st["docs-review"] = {"first_turn_seen": True, "awaiting_turn": False}
        herdr.births["docs-review"] = 1000.0
        owned(herdr, st, "docs-review")
        for _ in range(2):
            rt.docs_review(status, st, clock.now())
            clock.t += 1
        assert herdr.runs == []
        assert herdr.prompts == [] and store.rows == {}
        record.assert_not_called()
        rows.append({"id": 3, "commit": "c0ffee3", "squash": "sq3", "time": "2026-12-03T00:00:00Z"})
        rt.docs_review(status, st, clock.now())
        assert len(store.rows) == 1 and len(herdr.prompts) == 1
        assert store.rows[1]["kind"] == "REQUEST" and store.rows[1]["target"] == "docs-review"
        assert "c0ffee3" in store.rows[1]["body"]
        return

    assert herdr.runs == [] and herdr.prompts == [] and store.rows == {}
    if case == "fix-then-docs":
        rows.append({"id": 1, "commit": "f1", "squash": "fix-sq", "time": "2026-12-01T00:00:00Z", "kind": "fix"})
        rt.docs_review(status, st, clock.now())
        assert herdr.runs == [] and herdr.prompts == [] and store.rows == {}
        record.assert_not_called()
        assert st["_docs_review"]["high_water"] == 1
    rows.append({"id": 2 if case == "fix-then-docs" else 1, "commit": "c0ffee1", "squash": "sq1", "time": "2026-12-01T00:00:00Z"})
    if case in ("fix-then-docs", "fix-last"):
        rows[-1]["kind"] = "docs"
    if case == "second-waits":
        rows.append({"id": 2, "commit": "c0ffee2", "squash": "sq2", "time": "2026-12-02T00:00:00Z"})
    for _ in range(2):
        rt.docs_review(status, st, clock.now())
        clock.t += 1
    assert len(herdr.runs) == 1
    assert herdr.runs[0][0] == ("p-reviewer-b" if case == "custom-seat" else "p-docs-review")
    assert herdr.prompts == []
    status[key] = "idle"
    st[key].update(first_turn_seen=True, awaiting_turn=False)
    owned(herdr, st, key)
    rt.docs_review(status, st, clock.now())
    assert len(store.rows) == 1
    first = store.rows[1]
    assert (first["kind"], first["target"], first["state"]) == ("REQUEST", key, "delivered")
    report = tmp_path / "land" / "docs-review" / "c0ffee1.md"
    assert all(token in first["body"] for token in ("c0ffee1", "sq1", str(report)))
    assert len(herdr.prompts) == 1 and herdr.prompts[0][0] == key
    assert all(token in herdr.prompts[0][1] for token in ("c0ffee1", "sq1", str(report)))
    if case == "custom-seat":
        assert all(pane != "p-docs-review" for pane, _ in herdr.runs)
        assert all(target != "docs-review" for target, _ in herdr.prompts)
        assert all(row["target"] != "docs-review" for row in store.rows.values())
    status[key] = "working"
    for _ in range(2):
        clock.t += 1
        rt.docs_review(status, st, clock.now())
    assert len(store.rows) == 1 and len(herdr.prompts) == 1
    record.assert_not_called()

    status[key] = "idle"
    st[key]["awaiting_turn"] = False
    clock.t += 1
    rt.docs_review(status, st, clock.now())
    record.assert_called_once()
    if case == "second-waits":
        assert len(store.rows) == 1
    root_arg, commit_arg, report_arg = record.call_args.args
    assert root_arg == tmp_path and commit_arg == "c0ffee1" and Path(report_arg) == report
    if case == "fix-last":
        rows.append({"id": 2, "commit": "f2", "squash": "fix-sq", "time": "2026-12-02T00:00:00Z", "kind": "fix"})
    clock.t += 1
    rt.docs_review(status, st, clock.now())
    assert len(herdr.runs) == 1
    assert st["_docs"] == {"sentinel": "untouched"}
    record.assert_called_once()
    if case == "fix-last":
        assert st["_docs_review"]["high_water"] == 2
    if case in ("one-commit", "custom-seat", "fix-then-docs", "fix-last"):
        assert len(store.rows) == 1 and len(herdr.prompts) == 1
    else:
        assert len(store.rows) == 2 and len(herdr.prompts) == 2
        second = store.rows[2]
        assert (second["kind"], second["target"], second["state"]) == ("REQUEST", "docs-review", "delivered")
        second_report = tmp_path / "land" / "docs-review" / "c0ffee2.md"
        assert all(token in second["body"] for token in ("c0ffee2", "sq2", str(second_report)))
        assert herdr.prompts[1][0] == "docs-review"
