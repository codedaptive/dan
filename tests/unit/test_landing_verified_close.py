from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.folders.close_verified_order import close_verified_order
from dan.landing.folders.record_zone_order_test import record_zone_order_test
from dan.model.policy_result import PolicyResult


@pytest.mark.parametrize("receipts, recorded", [
    (("checks/zone-pass.json",), True),
    ((), False),
    (("",), False),
], ids=["receipt", "no-receipts", "empty-receipt"])
def test_record_zone_order_test(receipts, recorded):
    promotion = SimpleNamespace(record_result=Mock())
    ports = SimpleNamespace(promotion=promotion, promotion_store=Path("team/ccwko/store"),
                            clock=SimpleNamespace(now=lambda: 0), actor="land")

    result_id = record_zone_order_test(ports, order="order-a", zone="app", revision="rev-a", receipts=receipts)

    if not recorded:
        assert result_id is None
        promotion.record_result.assert_not_called()
        return
    promotion.record_result.assert_called_once()
    call = promotion.record_result.call_args
    result = call.args[1]
    assert call.args[0] == "order-a" and call.kwargs["store"] == Path("team/ccwko/store")
    assert isinstance(result, PolicyResult)
    assert result.id and result_id == result.id
    assert (result.name, result.outcome, result.revision, result.scope) == ("zone-test", "pass", "rev-a", "app")
    assert result.evidence == ("checks/zone-pass.json",)


@pytest.mark.parametrize("case", [
    "success", "absent-order", "missing-store", "malformed", "empty", "zone-missing", "push-missing",
    "zone-failed", "push-failed", "zone-stale", "push-stale", "zone-wrong-kind", "push-wrong-kind",
    "zone-wrong-id", "push-wrong-id", "zone-empty-evidence", "push-empty-evidence", "remote-mismatch",
])
def test_close_verified_order(case):
    events = Mock()
    promotion = SimpleNamespace(record_result=Mock(), stored_results=Mock())
    feature_policy = SimpleNamespace(close=Mock(return_value={}))
    events.attach_mock(promotion.record_result, "record")
    events.attach_mock(promotion.stored_results, "read")
    events.attach_mock(feature_policy.close, "close")
    ports = SimpleNamespace(promotion=promotion, feature_policy=feature_policy,
                            promotion_store=Path("team/ccwko/store"),
                            clock=SimpleNamespace(now=lambda: 0), actor="land")
    zone_result = PolicyResult("test-id", "zone-test", "pass", "rev-a", "app", "2026-12-29T12:00:00Z",
                               "land", ("checks/zone-pass.json",))

    def read_results(order, *, store):
        assert order == "order-a" and store == Path("team/ccwko/store")
        push = promotion.record_result.call_args.args[1]
        test = zone_result
        if case == "zone-failed":
            test = replace(test, outcome="fail")
        if case == "push-failed":
            push = replace(push, outcome="fail")
        if case == "zone-stale":
            test = replace(test, revision="old-rev")
        if case == "push-stale":
            push = replace(push, revision="old-rev")
        if case == "zone-wrong-kind":
            test = replace(test, name="approval")
        if case == "push-wrong-kind":
            push = replace(push, name="approval")
        if case == "zone-wrong-id":
            test = replace(test, id="different-test-id")
        if case == "push-wrong-id":
            push = replace(push, id="different-push-id")
        if case == "zone-empty-evidence":
            test = replace(test, evidence=())
        if case == "push-empty-evidence":
            push = replace(push, evidence=())
        if case in ("absent-order", "missing-store", "malformed", "empty"):
            return SimpleNamespace(state=case, results=())
        results = (() if case == "zone-missing" else (test,)) + (() if case == "push-missing" else (push,))
        return SimpleNamespace(state="results", results=results)

    promotion.stored_results.side_effect = read_results
    closed = close_verified_order(ports, order="order-a", zone="app", revision="rev-a", zone_test_id="test-id",
                                  ref="refs/heads/app", sha="different-rev" if case == "remote-mismatch" else "rev-a")

    if case == "remote-mismatch":
        assert closed is False
        promotion.record_result.assert_not_called()
        promotion.stored_results.assert_not_called()
        feature_policy.close.assert_not_called()
        return
    promotion.record_result.assert_called_once()
    recorded = promotion.record_result.call_args
    push = recorded.args[1]
    assert recorded.args[0] == "order-a" and recorded.kwargs["store"] == Path("team/ccwko/store")
    assert isinstance(push, PolicyResult) and push.id and push.id != "test-id"
    assert (push.name, push.outcome, push.revision, push.scope) == ("push-verified", "pass", "rev-a", "app")
    assert "refs/heads/app" in " ".join(push.evidence) and "rev-a" in " ".join(push.evidence)
    promotion.stored_results.assert_called_once_with("order-a", store=Path("team/ccwko/store"))
    if case != "success":
        assert closed is False
        feature_policy.close.assert_not_called()
        assert [call[0] for call in events.mock_calls] == ["record", "read"]
        return
    assert closed is True
    feature_policy.close.assert_called_once()
    call = feature_policy.close.call_args
    assert call.args[0] == "order-a" and call.kwargs["store"] == Path("team/ccwko/store")
    assert tuple(call.kwargs["evidence"]) == ("test-id", push.id)
    assert not call.kwargs.get("removed", False)
    assert not call.kwargs.get("kept") and call.kwargs.get("clean_failed") is None
    assert [call[0] for call in events.mock_calls] == ["record", "read", "close"]
