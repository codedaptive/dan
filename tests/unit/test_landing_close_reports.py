from pathlib import Path
from unittest.mock import Mock, call

import pytest

from dan.landing.folders.plan_close_reports import plan_close_reports
from dan.model.policy_fault import PolicyFault
from dan.testing.landing_folders import FakeLifecycle, LifecycleFact


@pytest.mark.parametrize(
    "case,expected_calls,missing_items",
    [
        pytest.param("new", ("join", "zone-test-pass", "push-verified"), (), id="new"),
        pytest.param("distinct-remote", ("join", "zone-test-pass", "push-verified"), (), id="saved-remote-sha"),
        pytest.param("partial", ("zone-test-pass", "push-verified"), (), id="partial-retry"),
        pytest.param("later-tested-no-join", ("zone-test-pass", "push-verified"), (), id="later-tested-no-join"),
        pytest.param("rejoin-unproven", (), (), id="different-join-without-prior-proof"),
        pytest.param("rejoin-wrong-prior", (), (), id="different-join-with-unrelated-prior"),
        pytest.param("complete", (), (), id="equal-history-no-replay"),
        pytest.param("unknown-set", ("zone-test-pass", "push-verified"), (), id="history-set-unknown"),
        pytest.param("unknown-outcome", ("push-verified",), (), id="history-outcome-unknown"),
        pytest.param("unknown-remote", (), (), id="history-remote-unknown"),
        pytest.param("repeated-equal", ("zone-test-pass", "push-verified"), (), id="identical-repeat"),
        pytest.param("no-set", ("join", "zone-test-pass", "push-verified"), (), id="saved-no-set"),
        pytest.param("present-join-no-set", ("zone-test-pass", "push-verified"), (), id="present-join-no-saved-set"),
        pytest.param("missing-join-no-set", (), ("join",), id="missing-join-no-saved-set"),
        pytest.param("out-of-order", (), (), id="test-before-join"),
        pytest.param("mismatch", (), (), id="late-history-mismatch"),
        pytest.param("repeated-conflict", (), (), id="conflicting-repeat"),
        pytest.param("gap", (), (), id="history-gap"),
        pytest.param("missing-store", (), ("store",), id="missing-store"),
        pytest.param("history-fault", (), ("history",), id="history-policy-fault"),
        pytest.param("malformed-join", (), ("history",), id="history-join-revision-missing"),
        pytest.param("malformed-test", (), ("history",), id="history-test-revision-missing"),
        pytest.param("malformed-push", (), ("history",), id="history-pushed-missing"),
        pytest.param("missing-join", (), ("join",), id="missing-join-receipt"),
        pytest.param("missing-test", (), ("zone-test-pass",), id="missing-zone-test-receipt"),
        pytest.param("missing-push", (), ("push-verified",), id="missing-push-receipt"),
        pytest.param("missing-disposition", (), ("saved disposition",), id="missing-saved-disposition"),
        pytest.param("missing-many", (), ("store", "saved disposition"), id="all-missing-named"),
        pytest.param("attribution:join:at", (), (), id="join-at-missing"),
        pytest.param("attribution:join:actor", (), (), id="join-actor-missing"),
        pytest.param("attribution:zone-test-pass:at", (), (), id="zone-test-at-missing"),
        pytest.param("attribution:zone-test-pass:actor", (), (), id="zone-test-actor-missing"),
        pytest.param("attribution:push-verified:at", (), (), id="push-at-missing"),
        pytest.param("attribution:push-verified:actor", (), (), id="push-actor-missing"),
        pytest.param("attribution:join:actor:placeholder", (), (), id="join-placeholder-actor"),
    ],
)
def test_plan_close_reports(landing_case, capsys, case, expected_calls, missing_items):
    ports, _ = landing_case
    policy, lifecycle = Mock(), FakeLifecycle()
    policy.report_join.side_effect = lifecycle.report_join
    policy.report_zone_test.side_effect = lifecycle.report_zone_test
    policy.report_push_verified.side_effect = lifecycle.report_push_verified
    ports.feature_policy = policy
    ports.files.write_text = Mock(wraps=ports.files.write_text)
    ports.files.write_atomic = Mock(wraps=ports.files.write_atomic)
    ports.files.append = Mock(wraps=ports.files.append)
    store = Path("team/ccwko/store")
    lifecycle.register(store, "order-a")
    facts = {
        "join": {"revision": "rev-a", "set": "set-a", "at": "2026-12-29T10:00:00Z", "actor": "joiner"},
        "zone-test-pass": {"revision": "rev-a", "receipt": "checks/pass.json",
                           "at": "2026-12-29T11:00:00Z", "actor": "tester"},
        "push-verified": {"pushed": "rev-a", "remote": "rev-a", "ref": "refs/heads/app",
                          "at": "2026-12-29T12:00:00Z", "actor": "pusher"},
    }
    join = LifecycleFact(kind="join", revision="rev-a", set="set-a")
    tested = LifecycleFact(kind="zone-test-pass", revision="rev-a", outcome="passed")
    pushed = LifecycleFact(kind="push-verified", pushed="rev-a", remote="rev-a")
    history = ()
    missing = ()
    if case == "distinct-remote":
        facts["push-verified"]["remote"] = "actual-readback-sha"
    if case in ("partial", "later-tested-no-join", "rejoin-unproven", "rejoin-wrong-prior"):
        history = (join,)
    if case in ("later-tested-no-join", "rejoin-unproven", "rejoin-wrong-prior"):
        facts["zone-test-pass"]["revision"] = "rev-b"
        facts["push-verified"].update(pushed="rev-b", remote="rev-b")
    if case in ("rejoin-unproven", "rejoin-wrong-prior"):
        facts["join"].update(revision="rev-b", set="set-b")
    if case == "complete":
        history = (join, tested, pushed)
    if case == "unknown-set":
        history = (LifecycleFact(kind="join", revision="rev-a", set=None),)
    if case == "unknown-outcome":
        history = (join, LifecycleFact(kind="zone-test-pass", revision="rev-a", outcome=None))
    if case == "unknown-remote":
        history = (join, tested, LifecycleFact(kind="push-verified", pushed="rev-a", remote=None))
    if case == "repeated-equal":
        history = (join, LifecycleFact(kind="join", revision="rev-a", set="set-a"))
    if case == "no-set":
        facts["join"]["set"] = None
    if case in ("present-join-no-set", "missing-join-no-set"):
        del facts["join"]["set"]
    if case == "present-join-no-set":
        history = (join,)
    if case == "out-of-order":
        history = (tested, join)
    if case == "mismatch":
        history = (join, tested, LifecycleFact(kind="push-verified", pushed="rev-a", remote="rev-other"))
    if case == "repeated-conflict":
        history = (join, LifecycleFact(kind="join", revision="rev-other", set="set-a"))
    if case == "gap":
        history = (join, pushed)
    if case in ("missing-store", "missing-many"):
        store = None
    if case == "missing-join":
        del facts["join"]
    if case == "missing-test":
        del facts["zone-test-pass"]
    if case == "missing-push":
        del facts["push-verified"]
    if case in ("missing-disposition", "missing-many"):
        missing = ("saved disposition",)
    if case.startswith("attribution:"):
        _, kind, field, *placeholder = case.split(":")
        if placeholder:
            facts[kind][field] = "?"
        else:
            del facts[kind][field]
        history = (join,) if kind == "join" else ()
    policy.lifecycle_facts.return_value = history
    if case == "history-fault":
        policy.lifecycle_facts.side_effect = PolicyFault("unreadable-json")
    if case == "malformed-join":
        policy.lifecycle_facts.side_effect = PolicyFault("malformed", "history[0] kind=join")
    if case == "malformed-test":
        policy.lifecycle_facts.side_effect = PolicyFault("malformed", "history[1] kind=zone-test-pass")
    if case == "malformed-push":
        policy.lifecycle_facts.side_effect = PolicyFault("malformed", "history[2] kind=push-verified")

    if missing_items or case.startswith("attribution:") or case in ("mismatch", "repeated-conflict", "gap", "out-of-order", "rejoin-unproven", "rejoin-wrong-prior"):
        prior = {"prior_join_receipts": [{"revision": "rev-other", "set": "set-a",
                                          "at": "2026-12-28T10:00:00Z", "actor": "earlier-joiner"}]} if case == "rejoin-wrong-prior" else {}
        with pytest.raises(SystemExit) as refusal:
            plan_close_reports(ports, order="order-a", store=store, facts=facts, missing=missing, **prior)
        assert refusal.value.code == 3
        output = capsys.readouterr()
        diagnostic = output.out + output.err + str(refusal.value)
        assert "order-a" in diagnostic
        if missing_items:
            assert refusal.value.rule == "proof-unavailable"
            assert all(item in diagnostic for item in missing_items)
        elif case.startswith("attribution:"):
            assert refusal.value.rule == "attribution-missing"
            assert kind in diagnostic and field in diagnostic
        else:
            assert getattr(refusal.value, "rule", None) == "proof-mismatch" or "mismatch" in diagnostic
            if case in ("gap", "out-of-order"):
                assert "zone-test-pass" in diagnostic
                if case == "out-of-order":
                    assert "join" in diagnostic
            elif case in ("rejoin-unproven", "rejoin-wrong-prior"):
                assert "rev-a" in diagnostic and "rev-b" in diagnostic
            else:
                assert "rev-a" in diagnostic and "rev-other" in diagnostic
        policy.report_join.assert_not_called()
        policy.report_zone_test.assert_not_called()
        policy.report_push_verified.assert_not_called()
        policy.close.assert_not_called()
        ports.files.write_text.assert_not_called()
        ports.files.write_atomic.assert_not_called()
        ports.files.append.assert_not_called()
        if case in ("missing-store", "missing-many"):
            policy.lifecycle_facts.assert_not_called()
        if case == "history-fault" or case.startswith("malformed-"):
            policy.lifecycle_facts.assert_called_once_with("order-a", store=store)
        return

    report = plan_close_reports(ports, order="order-a", store=store, facts=facts, missing=missing)
    assert callable(report)
    policy.lifecycle_facts.assert_called_once_with("order-a", store=store)
    assert policy.mock_calls == [call.lifecycle_facts("order-a", store=store)]
    report()
    calls = {
        "join": call.report_join("order-a", store=store, at="2026-12-29T10:00:00Z", actor="joiner",
                                 revision="rev-a", set=facts["join"].get("set")),
        "zone-test-pass": call.report_zone_test("order-a", store=store, at="2026-12-29T11:00:00Z",
                                                actor="tester", revision="rev-b" if case == "later-tested-no-join" else "rev-a"),
        "push-verified": call.report_push_verified("order-a", store=store, at="2026-12-29T12:00:00Z",
                                                   actor="pusher", pushed="rev-b" if case == "later-tested-no-join" else "rev-a",
                                                   remote=("actual-readback-sha" if case == "distinct-remote" else
                                                           "rev-b" if case == "later-tested-no-join" else "rev-a")),
    }
    assert policy.mock_calls == [call.lifecycle_facts("order-a", store=store), *(calls[name] for name in expected_calls)]
