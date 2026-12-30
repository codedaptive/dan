import sys
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.model.policy_result import PolicyResult
from test_landing_close_disposition import CloseDisposition


@dataclass(frozen=True)
class LifecycleFact:
    kind: str
    revision: str | None = None
    set: str | None = None
    outcome: str | None = None
    pushed: str | None = None
    remote: str | None = None


@pytest.mark.parametrize("case, missing, conflict", [
    ("interrupted", (), ()),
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
    ports.actor = "land"
    ports.emit = Mock()
    team.save_wo = Mock(wraps=team.save_wo)
    ports.files.write_text = Mock(wraps=ports.files.write_text)
    ports.files.write_atomic = Mock(wraps=ports.files.write_atomic)
    ports.files.append = Mock(wraps=ports.files.append)
    tree = team.root / "wo/app/order-a"
    if case in ("kept-entries-missing", "clean-failed-error-missing"):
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
           "joined": "2026-12-29T12:00:00Z", "join_receipt": {"revision": "rev-a", "set": None}}
    if case not in ("disposition", "all"):
        rec["verified_close"] = deepcopy(saved)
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
    test = PolicyResult("test-id", "zone-test", "pass", "rev-a", "app", "2026-12-29T12:00:00Z",
                        "land", receipt)
    push = PolicyResult("push-id", "push-verified", "pass", "rev-a", "app", "2026-12-29T12:01:00Z",
                        "land", tuple(evidence))
    ports.promotion = SimpleNamespace(
        stored_results=Mock(return_value=SimpleNamespace(state="results", results=(test, push))),
        record_result=Mock(),
    )
    history = [LifecycleFact("join", revision="rev-a", set=None)]
    policy = SimpleNamespace(
        lifecycle_facts=Mock(side_effect=lambda order, *, store: None if case in ("history", "all") else tuple(history)),
        report_join=Mock(), report_zone_test=Mock(), report_push_verified=Mock(), close=Mock(),
    )
    ports.feature_policy = policy
    remove = Mock()
    args = dict(zone="app", revision="rev-a", zone_test_id="test-id", ref="refs/heads/later", sha="rev-later",
                state="open", remove=remove)

    if missing or conflict:
        with pytest.raises(SystemExit) as refusal:
            finish_zone_order(ports, team, rec, **args)
        assert refusal.value.code == 3
        if missing:
            assert refusal.value.rule == "proof-unavailable"
        diagnostic = " ".join(str(c.args[0]) for c in ports.emit.call_args_list if c.args) + str(refusal.value)
        assert "order-a" in diagnostic
        assert all(item in diagnostic for item in (*missing, *conflict))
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

    def interrupted_push(order, *, store, pushed, remote):
        history.append(LifecycleFact("push-verified", pushed=pushed, remote=remote))
        raise RuntimeError("interrupted")

    policy.report_push_verified.side_effect = interrupted_push
    with pytest.raises(RuntimeError, match="interrupted"):
        finish_zone_order(ports, team, rec, **args)
    policy.close.assert_not_called()
    history.insert(1, LifecycleFact("zone-test-pass", revision="rev-a", outcome="passed"))
    assert finish_zone_order(ports, team, rec, **args) == "removed"
    store = Path("team/ccwko/store")
    policy.report_zone_test.assert_called_once_with("order-a", store=store, revision="rev-a")
    policy.report_push_verified.assert_called_once_with("order-a", store=store, pushed="rev-a", remote="rev-a")
    policy.report_join.assert_not_called()
    policy.close.assert_called_once()
    close = policy.close.call_args
    assert close.args == ("order-a",) and close.kwargs["store"] == store
    assert tuple(close.kwargs["evidence"]) == ("test-id", "push-id")
    assert close.kwargs["disposition"] == CloseDisposition("removed")
    assert rec["verified_close"] == saved
    ports.promotion.record_result.assert_not_called()
    remove.assert_not_called()
