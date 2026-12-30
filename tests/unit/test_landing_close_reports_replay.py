import sys
from copy import deepcopy
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.testing.landing_folders import FakeLifecycle, LifecycleFact
from test_landing_close_disposition import CloseDisposition


@pytest.mark.parametrize("case, missing, conflict", [
    ("interrupted", (), ()),
    ("interrupted-before-push", (), ()),
    ("rejoin-refused", (), ()),
    ("legacy-no-readback", (), ()),
    ("legacy-no-attribution", (), ()),
    ("disposition", ("saved disposition",), ()),
    ("kept-entries-missing", ("saved disposition",), ()),
    ("clean-failed-error-missing", ("saved disposition",), ()),
    ("history", ("history",), ()),
    ("store", ("store",), ()),
    ("all", ("saved disposition", "history", "store"), ()),
    ("stored-ref-missing", ("ref",), ()),
    ("stored-sha-missing", ("sha",), ()),
    ("saved-ref-missing", ("ref",), ()),
    ("saved-ref-stored-sha-missing", ("saved ref", "stored sha"), ()),
    ("saved-sha-missing", ("sha",), ()),
    ("stored-ref-empty", ("ref",), ()),
    ("stored-sha-empty", ("sha",), ()),
    ("saved-ref-empty", ("ref",), ()),
    ("saved-sha-empty", ("sha",), ()),
    ("stored-ref-conflict", (), ("refs/heads/app", "refs/heads/other")),
    ("stored-sha-conflict", (), ("rev-a", "rev-other")),
    ("test-receipt-missing", ("receipt",), ()),
    ("test-receipt-empty", ("receipt",), ()),
])
def test_finish_zone_order_report_replay(landing_case, monkeypatch, case, missing, conflict):
    module = ModuleType("dan.model.close_disposition")
    module.CloseDisposition = CloseDisposition
    monkeypatch.setitem(sys.modules, module.__name__, module)
    from dan.landing.folders.finish_zone_order import finish_zone_order

    ports, team = landing_case
    ports.promotion_store = None if case in ("store", "all") else Path("team/ccwko/store")
    ports.actor = "later-closer"
    ports.clock = SimpleNamespace(now=lambda: 1800000000)
    ports.emit = Mock()
    team.save_wo = Mock(wraps=team.save_wo)
    ports.files.write_text = Mock(wraps=ports.files.write_text)
    ports.files.write_atomic = Mock(wraps=ports.files.write_atomic)
    ports.files.append = Mock(wraps=ports.files.append)
    tree = team.root / "wo/app/order-a"
    if case in ("kept-entries-missing", "clean-failed-error-missing", "rejoin-refused"):
        ports.files.ensure_folder(tree)
    ports.files.ensure_folder = Mock(wraps=ports.files.ensure_folder)
    ports.files.remove_tree = Mock(wraps=ports.files.remove_tree)
    saved = {"kind": "removed", "ids": ["test-id", "push-id"], "revision": "rev-a",
             "ref": "refs/heads/app", "sha": "rev-a", "error": ""}
    if case == "kept-entries-missing":
        saved["kind"] = "kept"
    if case == "clean-failed-error-missing":
        saved["kind"] = "clean-failed"
        del saved["error"]
    if case in ("saved-ref-missing", "saved-ref-stored-sha-missing"):
        del saved["ref"]
    if case == "saved-sha-missing":
        del saved["sha"]
    if case == "saved-ref-empty":
        saved["ref"] = ""
    if case == "saved-sha-empty":
        saved["sha"] = ""
    rec = {"wo": "order-a", "zone": "app", "tree": str(tree), "workspace": "order-a",
           "joined": "2026-12-29T09:00:00Z",
           "join_receipt": {"revision": "rev-a", "set": None, "at": "2026-12-29T10:00:00Z", "actor": "joiner"}}
    if case != "legacy-no-readback":
        rec["push_readback"] = {"revision": "rev-a", "ref": "refs/heads/app", "sha": "rev-a"}
        if case != "legacy-no-attribution":
            rec["push_readback"].update(at="2026-12-29T12:00:00Z", actor="pusher")
    if case not in ("disposition", "all", "rejoin-refused"):
        rec["verified_close"] = deepcopy(saved)
    if case == "rejoin-refused":
        rec["prior_join_receipts"] = [deepcopy(rec["join_receipt"])]
        rec["join_receipt"] = {"revision": "rev-b", "set": "set-b", "at": "2026-12-29T14:00:00Z", "actor": "rejoiner"}
        rec["push_readback"].update(revision="rev-b", sha="rev-b", at="2026-12-29T16:00:00Z", actor="b-pusher")
    before = deepcopy(rec)
    receipt = () if case == "test-receipt-missing" else ("",) if case == "test-receipt-empty" else ("checks/zone-pass.json",)
    evidence = ["ref=refs/heads/app", "sha=rev-a", "zone-test-id=test-id"]
    if case == "stored-ref-missing":
        evidence.remove("ref=refs/heads/app")
    if case in ("stored-sha-missing", "saved-ref-stored-sha-missing"):
        evidence.remove("sha=rev-a")
    if case == "stored-ref-empty":
        evidence[0] = "ref="
    if case == "stored-sha-empty":
        evidence[1] = "sha="
    if case == "stored-ref-conflict":
        evidence[0] = "ref=refs/heads/other"
    if case == "stored-sha-conflict":
        evidence[1] = "sha=rev-other"
    test = PolicyResult("test-id", "zone-test", "pass", "rev-a", "app", "2026-12-29T11:00:00Z",
                        "tester", receipt)
    push = PolicyResult("push-id", "push-verified", "pass", "rev-a", "app", "2026-12-29T13:00:00Z",
                        "later-closer", tuple(evidence))
    if case == "rejoin-refused":
        test = PolicyResult("test-id", "zone-test", "pass", "rev-b", "app", "2026-12-29T15:00:00Z",
                            "b-tester", ("checks/zone-b-pass.json",))
    results = [test] if case == "rejoin-refused" else [test, push]
    ports.promotion = SimpleNamespace(
        stored_results=Mock(side_effect=lambda order, *, store: SimpleNamespace(state="results", results=tuple(results))),
        record_result=Mock(side_effect=lambda order, result, *, store: results.append(result)),
    )
    lifecycle = FakeLifecycle()
    lifecycle.register(ports.promotion_store, "order-a")
    history = lifecycle.history.setdefault(lifecycle.key(ports.promotion_store, "order-a"),
                                           [LifecycleFact(kind="join", revision="rev-a", set=None)])
    policy = SimpleNamespace(
        lifecycle_facts=Mock(side_effect=PolicyFault("absent") if case in ("history", "all")
                             else lifecycle.lifecycle_facts),
        report_join=Mock(side_effect=lifecycle.report_join),
        report_zone_test=Mock(side_effect=lifecycle.report_zone_test),
        report_push_verified=Mock(), close=Mock(),
    )
    ports.feature_policy = policy
    remove = Mock()
    args = dict(zone="app", revision="rev-a", zone_test_id="test-id", ref="refs/heads/later", sha="rev-later",
                state="open", remove=remove)
    if case == "rejoin-refused":
        args.update(revision="rev-b", ref="refs/heads/app", sha="rev-b")
        with pytest.raises(SystemExit) as refusal:
            finish_zone_order(ports, team, rec, **args)
        assert refusal.value.code == 3
        assert refusal.value.rule == "already-joined"
        assert any("already-joined" in str(c.args) for c in ports.emit.call_args_list)
        policy.report_join.assert_called_once_with("order-a", store=ports.promotion_store,
                                                   at="2026-12-29T14:00:00Z", actor="rejoiner",
                                                   revision="rev-b", set="set-b")
        assert history == [LifecycleFact(kind="join", revision="rev-a", set=None)]
        policy.report_zone_test.assert_not_called()
        policy.report_push_verified.assert_not_called()
        policy.close.assert_not_called()
        assert rec["prior_join_receipts"] == before["prior_join_receipts"]
        assert rec["join_receipt"] == before["join_receipt"]
        assert rec["push_readback"] == before["push_readback"]
        ports.files.remove_tree.assert_not_called()
        remove.assert_not_called()
        return

    if missing or conflict or case.startswith("legacy-"):
        with pytest.raises(SystemExit) as refusal:
            finish_zone_order(ports, team, rec, **args)
        assert refusal.value.code == 3
        if missing:
            assert refusal.value.rule == "proof-unavailable"
        if case.startswith("legacy-"):
            assert refusal.value.rule == "attribution-missing"
        diagnostic = " ".join(str(c.args[0]) for c in ports.emit.call_args_list if c.args) + str(refusal.value)
        assert "order-a" in diagnostic
        assert all(item in diagnostic for item in (*missing, *conflict))
        if case.startswith("legacy-"):
            assert all(item in diagnostic for item in ("push-verified", "at", "actor"))
        assert rec == before
        team.save_wo.assert_not_called()
        policy.report_join.assert_not_called()
        policy.report_zone_test.assert_not_called()
        policy.report_push_verified.assert_not_called()
        policy.close.assert_not_called()
        ports.promotion.record_result.assert_not_called()
        ports.files.write_text.assert_not_called()
        ports.files.write_atomic.assert_not_called()
        ports.files.append.assert_not_called()
        ports.files.ensure_folder.assert_not_called()
        ports.files.remove_tree.assert_not_called()
        remove.assert_not_called()
        return

    def interrupted_push(order, *, store, at, actor, pushed, remote):
        assert (at, actor) == ("2026-12-29T12:00:00Z", "pusher")
        answer = None
        if case != "interrupted-before-push" or policy.report_push_verified.call_count > 1:
            answer = lifecycle.report_push_verified(order, store=store, at=at, actor=actor, pushed=pushed,
                                                    remote=remote)
        if policy.report_push_verified.call_count == 1:
            raise RuntimeError("interrupted")
        return answer

    policy.report_push_verified.side_effect = interrupted_push
    with pytest.raises(RuntimeError, match="interrupted"):
        finish_zone_order(ports, team, rec, **args)
    policy.close.assert_not_called()
    ports.actor = "retry-closer"
    ports.clock = SimpleNamespace(now=lambda: 1800100000)
    assert finish_zone_order(ports, team, rec, **args) == "removed"
    store = Path("team/ccwko/store")
    policy.report_zone_test.assert_called_once_with("order-a", store=store, at="2026-12-29T11:00:00Z",
                                                    actor="tester", revision="rev-a")
    assert policy.report_push_verified.call_count == (2 if case == "interrupted-before-push" else 1)
    for recorded in policy.report_push_verified.call_args_list:
        assert recorded.args == ("order-a",)
        assert recorded.kwargs == {"store": store, "at": "2026-12-29T12:00:00Z", "actor": "pusher",
                                   "pushed": "rev-a", "remote": "rev-a"}
    policy.report_join.assert_not_called()
    policy.close.assert_called_once()
    close = policy.close.call_args
    assert close.args == ("order-a",) and close.kwargs["store"] == store
    assert tuple(close.kwargs["evidence"]) == ("test-id", "push-id")
    assert close.kwargs["disposition"] == CloseDisposition("removed")
    assert rec["verified_close"] == saved
    ports.promotion.record_result.assert_not_called()
    remove.assert_not_called()
