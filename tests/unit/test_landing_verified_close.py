from dataclasses import dataclass, fields, replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.features.require_verified_predecessor import require_verified_predecessor
from dan.landing.folders.close_verified_order import close_verified_order
from dan.landing.folders.record_zone_order_test import record_zone_order_test
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.testing.landing_folders import FakeLifecycle


@dataclass(frozen=True)
class _CloseDisposition:
    kind: str
    error: str = ""
    kept: tuple[str, ...] = ()


@pytest.mark.parametrize("receipts, session, recorded", [
    (("checks/zone-pass.json",), "test-session", True),
    ((), "test-session", False),
    (("",), "test-session", False),
    ((), None, False),
    (("checks/zone-pass.json",), None, None),
], ids=["receipt", "no-receipts", "empty-receipt", "no-receipts-no-session", "missing-session"])
def test_record_zone_order_test(receipts, session, recorded):
    promotion = SimpleNamespace(record_result=Mock())
    ports = SimpleNamespace(promotion=promotion, promotion_store=Path("team/ccwko/store"),
                            clock=SimpleNamespace(now=lambda: 0), actor="other-actor",
                            env={"CODETEAM_SESSION": session} if session is not None else {},
                            emit=Mock(), stderr=lambda: None)

    if recorded is None:
        with pytest.raises(SystemExit) as refusal:
            record_zone_order_test(ports, order="order-a", zone="app", revision="rev-a", receipts=receipts)
        assert refusal.value.code == 3 and refusal.value.rule == "attribution-missing"
        diagnostic = str(ports.emit.call_args.args[0])
        assert all(item in diagnostic for item in ("order-a", "zone-test-pass", "actor"))
        promotion.record_result.assert_not_called()
        return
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
    assert (result.at, result.actor) == ("1970-01-01T00:00:00Z", "test-session")
    assert result.evidence == ("checks/zone-pass.json",)


@pytest.mark.parametrize("case", [
    "removed", "kept", "clean-failed", "absent-order", "missing-store", "malformed", "empty",
    "no-initial-zone-result", "zone-missing", "push-missing", "zone-failed", "push-failed", "zone-stale", "push-stale",
    "zone-wrong-kind", "push-wrong-kind", "zone-wrong-scope", "push-wrong-scope", "zone-wrong-id",
    "push-wrong-id", "zone-empty-evidence", "push-empty-evidence", "remote-mismatch", "missing-test-id",
    "missing-ref", "missing-sha", "stored-ref-mismatch", "stored-sha-mismatch",
    "superseded-test-id", "superseded-push-id", "duplicate-test-id", "duplicate-push-id",
])
def test_close_verified_order(case):
    events = Mock()
    promotion = SimpleNamespace(record_result=Mock(), stored_results=Mock())
    lifecycle = FakeLifecycle()
    lifecycle.register(Path("team/ccwko/store"), "order-a")
    feature_policy = SimpleNamespace(
        lifecycle_facts=lifecycle.lifecycle_facts, report_join=Mock(side_effect=lifecycle.report_join),
        report_zone_test=Mock(side_effect=lifecycle.report_zone_test),
        report_push_verified=Mock(side_effect=lifecycle.report_push_verified), close=Mock(return_value={}))
    disposition = _CloseDisposition(case, error="permission denied" if case == "clean-failed" else "",
                                    kept=("local.txt", "scratch.db") if case == "kept" else ())
    disposition_for = Mock(return_value=disposition)
    events.attach_mock(promotion.record_result, "record")
    events.attach_mock(promotion.stored_results, "read")
    events.attach_mock(feature_policy.report_join, "join")
    events.attach_mock(feature_policy.report_zone_test, "zone_test")
    events.attach_mock(feature_policy.report_push_verified, "push_verified")
    events.attach_mock(disposition_for, "disposition")
    events.attach_mock(feature_policy.close, "close")
    ports = SimpleNamespace(promotion=promotion, feature_policy=feature_policy,
                            promotion_store=Path("team/ccwko/store"), emit=Mock(), stderr=lambda: None,
                            clock=SimpleNamespace(now=lambda: 1800000000), actor="later-closer")
    zone_result = PolicyResult("test-id", "zone-test", "pass", "rev-a", "app", "2026-12-29T11:00:00Z",
                               "tester", ("checks/zone-pass.json",))

    def read_results(order, *, store):
        assert order == "order-a" and store == Path("team/ccwko/store")
        if not promotion.record_result.called:
            return (SimpleNamespace(state="empty", results=()) if case == "no-initial-zone-result"
                    else SimpleNamespace(state="results", results=(zone_result,)))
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
        if case == "zone-wrong-scope":
            test = replace(test, scope="other")
        if case == "push-wrong-scope":
            push = replace(push, scope="other")
        if case == "zone-wrong-id":
            test = replace(test, id="different-test-id")
        if case == "push-wrong-id":
            push = replace(push, id="different-push-id")
        if case == "zone-empty-evidence":
            test = replace(test, evidence=())
        if case == "push-empty-evidence":
            push = replace(push, evidence=())
        if case == "stored-ref-mismatch":
            push = replace(push, evidence=("ref=refs/heads/other", "sha=rev-a", "zone-test-id=test-id"))
        if case == "stored-sha-mismatch":
            push = replace(push, evidence=("ref=refs/heads/app", "sha=rev-other", "zone-test-id=test-id"))
        if case in ("absent-order", "missing-store", "malformed", "empty"):
            return SimpleNamespace(state=case, results=())
        results = (() if case == "zone-missing" else (test,)) + (() if case == "push-missing" else (push,))
        if case == "superseded-test-id":
            results += (replace(test, id="later-test-id", supersedes="test-id"),)
        if case == "superseded-push-id":
            results += (replace(push, id="later-push-id", supersedes=push.id),)
        if case == "duplicate-test-id":
            results += (test,)
        if case == "duplicate-push-id":
            results += (push,)
        return SimpleNamespace(state="results", results=results)

    promotion.stored_results.side_effect = read_results
    kwargs = dict(order="order-a", zone="app", revision="rev-a",
                  zone_test_id=None if case == "missing-test-id" else "test-id",
                  ref="" if case == "missing-ref" else "refs/heads/app",
                  sha="" if case == "missing-sha" else "different-rev" if case == "remote-mismatch" else "rev-a",
                  join_receipt={"revision": "rev-a", "set": None, "at": "2026-12-29T10:00:00Z",
                                "actor": "joiner"},
                  push_readback={"revision": "rev-a", "ref": "" if case == "missing-ref" else "refs/heads/app",
                                 "sha": "" if case == "missing-sha" else "different-rev" if case == "remote-mismatch" else "rev-a",
                                 "at": "2026-12-29T12:00:00Z", "actor": "pusher"},
                  disposition_for=disposition_for)
    missing_result = ("zone-missing", "zone-wrong-id", "push-missing", "push-wrong-id")
    missing_readback = ("absent-order", "missing-store", "malformed", "empty")
    unavailable = ("missing-test-id", "missing-ref", "missing-sha", "zone-empty-evidence", "push-empty-evidence",
                   "no-initial-zone-result", *missing_result, *missing_readback)
    mismatch = ("remote-mismatch", "stored-ref-mismatch", "stored-sha-mismatch")
    if case in (*unavailable, *mismatch):
        with pytest.raises(SystemExit) as refusal:
            close_verified_order(ports, **kwargs)
        assert refusal.value.code == 3
        assert refusal.value.rule == ("proof-unavailable" if case in unavailable else "proof-mismatch")
        if case in (*missing_result, *missing_readback, "no-initial-zone-result"):
            diagnostic = " ".join(str(call.args[0]) for call in ports.emit.call_args_list if call.args)
            assert "stored" in diagnostic and "result" in diagnostic
            if case == "no-initial-zone-result":
                assert "test-id" in diagnostic
                promotion.record_result.assert_not_called()
            elif case in missing_readback:
                assert "test-id" in diagnostic and promotion.record_result.call_args.args[1].id in diagnostic
            else:
                expected_id = "test-id" if case.startswith("zone-") else promotion.record_result.call_args.args[1].id
                assert expected_id in diagnostic
        disposition_for.assert_not_called()
        feature_policy.report_join.assert_not_called()
        feature_policy.report_zone_test.assert_not_called()
        feature_policy.report_push_verified.assert_not_called()
        feature_policy.close.assert_not_called()
        return
    closed = close_verified_order(ports, **kwargs)
    promotion.record_result.assert_called_once()
    recorded = promotion.record_result.call_args
    push = recorded.args[1]
    assert recorded.args[0] == "order-a" and recorded.kwargs["store"] == Path("team/ccwko/store")
    assert isinstance(push, PolicyResult) and push.id and push.id != "test-id"
    assert (push.name, push.outcome, push.revision, push.scope) == ("push-verified", "pass", "rev-a", "app")
    assert "refs/heads/app" in " ".join(push.evidence) and "rev-a" in " ".join(push.evidence)
    assert "zone-test-id=test-id" in push.evidence
    assert promotion.stored_results.call_count == 2
    for call in promotion.stored_results.call_args_list:
        assert call.args == ("order-a",) and call.kwargs == {"store": Path("team/ccwko/store")}
    if case not in ("removed", "kept", "clean-failed"):
        assert closed is False
        disposition_for.assert_not_called()
        feature_policy.close.assert_not_called()
        assert [call[0] for call in events.mock_calls] == ["read", "record", "read"]
        return
    assert closed is True
    disposition_for.assert_called_once_with(("test-id", push.id))
    feature_policy.close.assert_called_once()
    call = feature_policy.close.call_args
    assert call.args == ("order-a",) and call.kwargs["store"] == Path("team/ccwko/store")
    assert tuple(call.kwargs["evidence"]) == ("test-id", push.id)
    assert call.kwargs["disposition"] is disposition
    assert (call.kwargs["disposition"].kind, call.kwargs["disposition"].error, call.kwargs["disposition"].kept) == (
        case, "permission denied" if case == "clean-failed" else "",
        ("local.txt", "scratch.db") if case == "kept" else ())
    assert not {"removed", "kept", "clean_failed"} & call.kwargs.keys()
    store = Path("team/ccwko/store")
    feature_policy.report_join.assert_called_once_with("order-a", store=store, at="2026-12-29T10:00:00Z",
                                                       actor="joiner", revision="rev-a", set=None)
    feature_policy.report_zone_test.assert_called_once_with("order-a", store=store, at="2026-12-29T11:00:00Z",
                                                            actor="tester", revision="rev-a")
    feature_policy.report_push_verified.assert_called_once_with("order-a", store=store, at="2026-12-29T12:00:00Z",
                                                                actor="pusher", pushed="rev-a", remote="rev-a")
    names = [call[0] for call in events.mock_calls]
    assert names.index("join") < names.index("zone_test") < names.index("push_verified") < names.index("disposition")
    assert names.index("disposition") < names.index("close")


@pytest.mark.parametrize("second_revision", ["rev-a", "rev-b", "named", "named-missing", "named-stale",
                                             "named-failed", "named-superseded"],
                         ids=["same-revision", "new-revision", "named-closing-ids", "named-missing",
                              "named-stale", "named-failed", "named-superseded"])
def test_close_verified_order_after_explicit_retry(second_revision):
    test_a = PolicyResult("test-a", "zone-test", "pass", "rev-a", "app", "2026-12-29T11:00:00Z",
                          "tester-a", ("receipt-a",))
    test_b = PolicyResult("test-b", "zone-test", "pass", "rev-b", "app", "2026-12-29T11:01:00Z",
                          "tester-b", ("receipt-b",))
    results, calls = [test_a, test_b], []

    def record(order, result, *, store):
        assert order == "order-a" and store == Path("team/ccwko/store")
        results.append(result)
        calls.append("record")

    def read(order, *, store):
        assert order == "order-a" and store == Path("team/ccwko/store")
        calls.append("read")
        if calls == ["read", "record", "read"]:
            return SimpleNamespace(state="malformed", results=())
        stored = tuple(results)
        if len(calls) > 3 and second_revision == "named-missing":
            stored = tuple(result for result in stored if result.id != "test-a")
        if len(calls) > 3 and second_revision == "named-stale":
            stored = tuple(replace(result, revision="old-rev") if result.id == "test-a" else result
                           for result in stored)
        if len(calls) > 3 and second_revision == "named-failed":
            stored = tuple(replace(result, outcome="fail") if result.id == "test-a" else result for result in stored)
        if len(calls) > 3 and second_revision == "named-superseded":
            stored += (replace(test_a, id="later-test", supersedes="test-a"),)
        return SimpleNamespace(state="results", results=stored)

    close = Mock(return_value={})
    disposition = _CloseDisposition("removed")
    disposition_for = Mock(return_value=disposition)
    lifecycle = FakeLifecycle()
    lifecycle.register(Path("team/ccwko/store"), "order-a")
    policy = SimpleNamespace(lifecycle_facts=lifecycle.lifecycle_facts,
                             report_join=Mock(side_effect=lifecycle.report_join),
                             report_zone_test=Mock(side_effect=lifecycle.report_zone_test),
                             report_push_verified=Mock(side_effect=lifecycle.report_push_verified), close=close)
    ports = SimpleNamespace(promotion_store=Path("team/ccwko/store"), clock=SimpleNamespace(now=lambda: 1800000000),
                            actor="later-closer", promotion=SimpleNamespace(record_result=record, stored_results=read),
                            feature_policy=policy, emit=Mock(), stderr=lambda: None)
    with pytest.raises(SystemExit) as refusal:
        close_verified_order(ports, order="order-a", zone="app", revision="rev-a", zone_test_id="test-a",
                             ref="refs/heads/app", sha="rev-a",
                             join_receipt={"revision": "rev-a", "set": None, "at": "2026-12-29T10:00:00Z",
                                           "actor": "joiner"},
                             push_readback={"revision": "rev-a", "ref": "refs/heads/app", "sha": "rev-a",
                                            "at": "2026-12-29T12:00:00Z", "actor": "pusher"},
                             disposition_for=disposition_for)
    assert refusal.value.code == 3 and refusal.value.rule == "proof-unavailable"
    assert calls == ["read", "record", "read"] and len(results) == 3
    policy.report_join.assert_not_called()
    policy.report_zone_test.assert_not_called()
    policy.report_push_verified.assert_not_called()
    disposition_for.assert_not_called()
    close.assert_not_called()
    previous = results[-1]
    ports.emit.reset_mock()
    named = second_revision.startswith("named")
    revision = "rev-a" if named else second_revision
    test_id = "test-a" if revision == "rev-a" else "test-b"
    retry = {"closing_ids": (test_id, previous.id)} if named else {}
    kwargs = dict(order="order-a", zone="app", revision=revision, zone_test_id=test_id,
                  ref="refs/heads/app", sha=revision,
                  join_receipt={"revision": revision, "set": None, "at": "2026-12-29T10:00:00Z", "actor": "joiner"},
                  push_readback={"revision": revision, "ref": "refs/heads/app", "sha": revision,
                                 "at": "2026-12-29T12:00:00Z", "actor": "pusher"},
                  disposition_for=disposition_for, **retry)
    if second_revision == "named-missing":
        with pytest.raises(SystemExit) as refusal:
            close_verified_order(ports, **kwargs)
        assert refusal.value.code == 3 and refusal.value.rule == "proof-unavailable"
        diagnostic = " ".join(str(call.args[0]) for call in ports.emit.call_args_list if call.args)
        assert "stored" in diagnostic and "result" in diagnostic and "test-a" in diagnostic
        assert calls == ["read", "record", "read", "read"] and len(results) == 3
        policy.report_join.assert_not_called()
        policy.report_zone_test.assert_not_called()
        policy.report_push_verified.assert_not_called()
        disposition_for.assert_not_called()
        close.assert_not_called()
        return
    closed = close_verified_order(ports, **kwargs)
    if named and second_revision != "named":
        assert closed is False
        assert calls == ["read", "record", "read", "read"] and len(results) == 3
        disposition_for.assert_not_called()
        close.assert_not_called()
        return
    assert closed is True
    if named:
        assert calls == ["read", "record", "read", "read"]
        assert len(results) == 3
        current = previous
    else:
        assert calls == ["read", "record", "read", "read", "record", "read"]
        assert len(results) == 4
        current = results[-1]
        assert previous.name == current.name == "push-verified" and previous.id != current.id
        assert current.supersedes == previous.id
        assert current.revision == revision and f"zone-test-id={test_id}" in current.evidence
    disposition_for.assert_called_once_with((test_id, current.id))
    close.assert_called_once()
    assert close.call_args.args == ("order-a",)
    assert tuple(close.call_args.kwargs["evidence"]) == (test_id, current.id)
    assert close.call_args.kwargs["store"] == Path("team/ccwko/store")
    assert close.call_args.kwargs["disposition"] is disposition
    assert not {"removed", "kept", "clean_failed"} & close.call_args.kwargs.keys()


@dataclass(frozen=True)
class _OrderIdentity:
    order: str
    group: str
    parent: str | None
    goal: str
    done_when: str
    attempt_of: str | None
    dependencies: tuple[str, ...]
    evidence = ("seed-evidence", "test-id", "push-id")

    def differences(self, other):
        return tuple(field.name for field in fields(self) if getattr(self, field.name) != getattr(other, field.name))


@pytest.mark.parametrize("case", [
    "verified", "reversed", "competing-pair", "opaque-evidence", "cumulative-evidence", "open", "withdrawn",
    "absent-state", "empty-state",
    "absent-identity", "goal-mismatch", "attempt-mismatch", "absent-results", "missing-store", "empty-results",
    "malformed-results", "no-closing-ids", "empty-closing-ids", "one-closing-id", "three-closing-ids",
    "duplicate-closing-id", "duplicate-result-id", "test-missing", "push-missing", "test-wrong-kind", "push-wrong-kind",
    "test-failed", "push-failed", "stale-pair", "close-fault-absent", "close-fault-no-close",
    "close-fault-ambiguous-close", "close-fault-malformed",
])
def test_require_verified_predecessor(case):
    identity = _OrderIdentity("previous", "app", "parent-a", "Build", "Done", "earlier", ("producer",))
    facts = {"group": "app", "parent": "parent-a", "goal": "Build", "done_when": "Done",
             "attempt_of": "earlier", "dependencies": ("producer",)}
    test = PolicyResult("test-id", "zone-test", "pass", "rev-a", "app", "2026-12-29T12:00:00Z",
                        "land", ("checks/zone-pass.json",))
    push = PolicyResult("push-id", "push-verified", "pass", "rev-a", "app", "2026-12-29T12:01:00Z",
                        "land", ("ref=refs/heads/app", "sha=rev-a", "zone-test-id=test-id"))
    other_test = replace(test, id="other-test")
    other_push = replace(push, id="other-push", evidence=("ref=refs/heads/app", "sha=rev-a",
                                                         "zone-test-id=other-test"))
    state = {"open": "open", "withdrawn": "withdrawn", "absent-state": None, "empty-state": ""}.get(case, "closed")
    if case == "absent-identity":
        identity = None
    elif case == "goal-mismatch":
        identity = replace(identity, goal="Different")
    elif case == "attempt-mismatch":
        identity = replace(identity, attempt_of="other")
    if case == "test-wrong-kind":
        test = replace(test, name="approval")
    if case == "push-wrong-kind":
        push = replace(push, name="approval")
    if case == "test-failed":
        test = replace(test, outcome="fail")
    if case == "push-failed":
        push = replace(push, outcome="fail")
    if case == "stale-pair":
        push = replace(push, revision="old-rev")
    if case == "opaque-evidence":
        test, push = replace(test, evidence=()), replace(push, evidence=("uninterpreted",))
    results = (() if case == "test-missing" else (test,)) + (() if case == "push-missing" else (push,))
    if case not in ("verified", "reversed", "opaque-evidence", "cumulative-evidence"):
        results += (other_test, other_push)
    if case == "cumulative-evidence":
        results += (replace(test, id="seed-evidence", name="approval"),)
    if case == "duplicate-result-id":
        results += (test,)
    closing_ids = {
        "no-closing-ids": None, "empty-closing-ids": (), "one-closing-id": ("test-id",),
        "three-closing-ids": ("test-id", "push-id", "other-test"),
        "duplicate-closing-id": ("test-id", "test-id"), "reversed": ("push-id", "test-id"),
    }.get(case, ("test-id", "push-id"))
    result_state = {"absent-results": "absent-order", "missing-store": "missing-store", "empty-results": "empty",
                    "malformed-results": "malformed"}.get(case, "results")
    if result_state != "results":
        results = ()
    ports = SimpleNamespace(
        promotion_store=Path("team/ccwko/store"), emit=Mock(), stderr=lambda: None,
        feature_policy=SimpleNamespace(order=Mock(return_value=identity), close_evidence=Mock(return_value=closing_ids)),
        promotion=SimpleNamespace(stored_results=Mock(return_value=SimpleNamespace(state=result_state, results=results))),
    )
    fault = case.removeprefix("close-fault-") if case.startswith("close-fault-") else None
    if fault:
        ports.feature_policy.close_evidence.side_effect = PolicyFault(fault)
    if case in ("verified", "reversed", "competing-pair", "opaque-evidence", "cumulative-evidence"):
        assert require_verified_predecessor(ports, "wo-cut", "previous", facts, state) is None
        ports.promotion.stored_results.assert_called_once_with("previous", store=Path("team/ccwko/store"))
    else:
        with pytest.raises(SystemExit) as refusal:
            require_verified_predecessor(ports, "wo-cut", "previous", facts, state)
        assert refusal.value.code == 3
        assert refusal.value.rule == (fault or ("predecessor-not-closed" if case == "withdrawn" else "predecessor-unverified"))
        message = str(ports.emit.call_args.args[0])
        assert "previous" in message
        if fault:
            assert fault in message
        if case == "withdrawn":
            assert "designer" in message.lower()
            ports.feature_policy.close_evidence.assert_not_called()
            ports.promotion.stored_results.assert_not_called()
        failing = {"one-closing-id": "test-id", "duplicate-closing-id": "test-id", "duplicate-result-id": "test-id",
                   "test-missing": "test-id", "push-missing": "push-id",
                   "test-wrong-kind": "test-id", "push-wrong-kind": "push-id", "test-failed": "test-id",
                   "push-failed": "push-id", "stale-pair": "push-id"}.get(case)
        if failing:
            assert failing in message
    if case != "withdrawn":
        ports.feature_policy.order.assert_called_once_with("previous", store=Path("team/ccwko/store"))
    if state == "closed" and case not in ("absent-identity", "goal-mismatch", "attempt-mismatch"):
        ports.feature_policy.close_evidence.assert_called_once_with("previous", store=Path("team/ccwko/store"))
