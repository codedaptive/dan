import sys
from copy import deepcopy
from dataclasses import dataclass, is_dataclass, replace
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.model.errors import JjError
from dan.model.pending_cleanup import PendingCleanup
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.testing.landing_folders import FakeLifecycle, folder_case


@dataclass(frozen=True)
class CloseDisposition:
    kind: str
    error: str = ""
    kept: tuple[str, ...] = ()


@pytest.mark.parametrize("case", [
    "removed", "kept", "bad-remote", "missing-test", "failed-test", "stale-test", "no-receipt",
    "remove-failed", "remove-failed-absent", "close-refused", "reappeared", "absent-without-attempt",
])
def test_finish_zone_order(case, monkeypatch):
    module = ModuleType("dan.model.close_disposition")
    module.CloseDisposition = CloseDisposition
    monkeypatch.setitem(sys.modules, module.__name__, module)
    from dan.landing.folders.finish_zone_order import finish_zone_order

    ports = folder_case()
    team = RequestTeam(ports)
    ports.promotion_store = Path("team/ccwko/store")
    ports.actor = "later-closer"
    ports.clock = SimpleNamespace(now=lambda: 1800000000)
    tree = team.root / "wo/app/order-a"
    ports.files.ensure_folder(tree)
    ports.files.write_text(tree / "work", "contents")
    ports.files.write_text(tree / "notes", "notes")
    if case == "absent-without-attempt":
        ports.files.remove_tree(tree)
    rec = {"wo": "order-a", "zone": "app", "tree": str(tree), "workspace": "order-a", "joined": "joined",
           "join_receipt": {"revision": "joined-rev", "set": "set-a", "at": "2026-12-29T10:00:00Z",
                            "actor": "joiner"},
           "push_readback": {"revision": "rev-a", "ref": "refs/heads/app",
                             "sha": "wrong" if case == "bad-remote" else "rev-a",
                             "at": "2026-12-29T12:00:00Z", "actor": "pusher"}}
    team.save_wo(rec)
    test = PolicyResult("test-id", "zone-test", "pass", "rev-a", "app", "2026-12-29T11:00:00Z",
                        "tester", ("receipt-a",))
    if case == "failed-test":
        test = replace(test, outcome="fail")
    if case == "stale-test":
        test = replace(test, revision="rev-old")
    if case == "no-receipt":
        test = replace(test, evidence=())
    results = [] if case == "missing-test" else [test]
    events, closes, pending, lifecycle = [], [], [], FakeLifecycle()
    lifecycle.register(ports.promotion_store, "order-a")

    def lifecycle_facts(order, *, store):
        assert order == "order-a" and store == ports.promotion_store
        events.append("history")
        return lifecycle.lifecycle_facts(order, store=store)

    def report_join(order, *, store, at, actor, revision, set=None):
        assert (order, store, at, actor, revision, set) == (
            "order-a", ports.promotion_store, "2026-12-29T10:00:00Z", "joiner", "joined-rev", "set-a")
        events.append("join")
        return lifecycle.report_join(order, store=store, at=at, actor=actor, revision=revision, set=set)

    def report_zone_test(order, *, store, at, actor, revision):
        assert (order, store, at, actor, revision) == (
            "order-a", ports.promotion_store, "2026-12-29T11:00:00Z", "tester", "rev-a")
        events.append("zone-test-pass")
        return lifecycle.report_zone_test(order, store=store, at=at, actor=actor, revision=revision)

    def report_push_verified(order, *, store, at, actor, pushed, remote):
        assert (order, store, at, actor, pushed, remote) == (
            "order-a", ports.promotion_store, "2026-12-29T12:00:00Z", "pusher", "rev-a", "rev-a")
        events.append("push-verified")
        return lifecycle.report_push_verified(order, store=store, at=at, actor=actor, pushed=pushed, remote=remote)

    def record(order, result, *, store):
        assert order == "order-a" and store == ports.promotion_store
        assert isinstance(result, PolicyResult)
        events.append("record")
        results.append(result)

    def read(order, *, store):
        assert order == "order-a" and store == ports.promotion_store
        events.append("read")
        return SimpleNamespace(state="results" if results else "empty", results=tuple(results))

    def close(order, *, store, evidence, disposition, **kwargs):
        assert order == "order-a" and store == ports.promotion_store
        assert is_dataclass(disposition) and type(disposition).__name__ == "CloseDisposition"
        assert type(disposition).__dataclass_params__.frozen
        assert disposition.kept == (("work", "notes") if case == "kept" else ())
        events.append("close")
        closes.append((tuple(evidence), disposition.kind, disposition.error))
        if case in ("close-refused", "reappeared") and len(closes) == 1:
            raise PolicyFault("close-refused")
        if disposition.kind == "clean-failed":
            pending.append(PendingCleanup(order, "app", disposition.error))
        return {}

    def cleanup_pending(*, store):
        assert store == ports.promotion_store
        events.append("pending")
        return tuple(pending)

    def cleanup_resolved(order, *, store, **kwargs):
        assert order == "order-a" and store == ports.promotion_store
        assert not ports.files.exists(tree)
        events.append("resolved")
        pending.clear()
        return {}

    def remove(*args, **kwargs):
        events.append("remove")
        if case in ("remove-failed", "remove-failed-absent") and events.count("remove") == 1:
            raise JjError("cannot remove folder")
        ports.files.remove_tree(tree)

    ports.promotion = SimpleNamespace(record_result=record, stored_results=read)
    ports.feature_policy = SimpleNamespace(close=close, cleanup_pending=cleanup_pending,
                                           cleanup_resolved=cleanup_resolved, lifecycle_facts=lifecycle_facts,
                                           report_join=report_join, report_zone_test=report_zone_test,
                                           report_push_verified=report_push_verified)
    args = dict(zone="app", revision="rev-a", zone_test_id="test-id", ref="refs/heads/app",
                sha="wrong" if case == "bad-remote" else "rev-a", state="open", remove=remove,
                deliberately_keep=("work", "notes") if case == "kept" else ())
    if case in ("absent-without-attempt", "missing-test", "no-receipt"):
        with pytest.raises(SystemExit) as refusal:
            finish_zone_order(ports, team, rec, **args)
        assert refusal.value.code == 3
        assert refusal.value.rule == "proof-unavailable"
        assert not closes and "remove" not in events
        assert not lifecycle.history
        assert ports.files.exists(tree / "work") == (case != "absent-without-attempt")
        if case == "missing-test":
            assert "record" not in events
        return

    try:
        finish_zone_order(ports, team, rec, **args)
    except PolicyFault:
        if case not in ("close-refused", "reappeared"):
            raise

    if case in ("bad-remote", "failed-test", "stale-test"):
        assert ports.files.exists(tree / "work")
        assert not closes and "remove" not in events
        return

    pushes = [result for result in results if result.name == "push-verified"]
    assert len(pushes) == 1
    assert (pushes[0].outcome, pushes[0].revision, pushes[0].scope) == ("pass", "rev-a", "app")
    assert closes[0][0] == ("test-id", pushes[0].id)
    assert events.index("record") < max(i for i, event in enumerate(events) if event == "read") < events.index("close")
    assert [event for event in events if event in ("history", "join", "zone-test-pass", "push-verified")] == [
        "history", "join", "zone-test-pass", "push-verified"]
    assert events.index("push-verified") < events.index("close")
    if case == "kept":
        assert ports.files.exists(tree / "work") and ports.files.exists(tree / "notes")
        assert "remove" not in events
        assert closes[0][1:] == ("kept", "")
        return
    assert events.index("remove") < events.index("close")
    if case in ("remove-failed", "remove-failed-absent"):
        assert ports.files.exists(tree / "work")
        assert closes[0][1:] == ("clean-failed", "cannot remove folder")
        assert pending == [PendingCleanup("order-a", "app", "cannot remove folder")]
        saved = deepcopy(team.wo("order-a"))
        if case == "remove-failed-absent":
            ports.files.remove_tree(tree)
            monkeypatch.setattr(team, "save_wo", Mock(wraps=team.save_wo))
            with pytest.raises(SystemExit) as refusal:
                finish_zone_order(ports, team, saved, **(args | {"state": "closed"}))
            assert refusal.value.code == 3
            assert refusal.value.rule == "proof-unavailable"
            assert team.wo("order-a")["verified_close"] == saved["verified_close"]
            assert saved["verified_close"]["kind"] == "clean-failed"
            team.save_wo.assert_not_called()
            assert events.count("remove") == 1 and "resolved" not in events
            assert len(closes) == 1
            assert pending == [PendingCleanup("order-a", "app", "cannot remove folder")]
            return
        finish_zone_order(ports, team, saved, **(args | {"state": "closed"}))
        assert not ports.files.exists(tree)
        assert events.index("pending") < len(events) - 1
        assert [event for event in events if event in ("pending", "remove", "resolved")] == [
            "remove", "pending", "remove", "resolved"]
        assert events[-1] == "resolved" and not pending and len(closes) == 1
        assert team.wo("order-a")["verified_close"]["kind"] == "removed"
    elif case in ("close-refused", "reappeared"):
        assert not ports.files.exists(tree)
        assert closes[0][1:] == ("removed", "")
        saved = deepcopy(team.wo("order-a"))
        assert saved.get("verified_close")
        if case == "reappeared":
            ports.files.ensure_folder(tree)
            ports.files.write_text(tree / "new-work", "new contents")
        try:
            finish_zone_order(ports, team, saved, **args)
        except PolicyFault:
            if case != "reappeared":
                raise
        assert events.count("remove") == 1
        assert [event for event in events if event in ("join", "zone-test-pass", "push-verified")] == [
            "join", "zone-test-pass", "push-verified"]
        if case == "reappeared":
            assert ports.files.read_text(tree / "new-work") == "new contents"
            assert len(closes) == 1
        else:
            assert not ports.files.exists(tree)
            assert len(closes) == 2 and closes[1] == closes[0]
        assert len([result for result in results if result.name == "push-verified"]) == 1
    else:
        assert not ports.files.exists(tree)
        assert closes[0][1:] == ("removed", "")
