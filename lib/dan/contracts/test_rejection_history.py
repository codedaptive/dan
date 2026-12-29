from dataclasses import replace

import pytest

from dan.contracts.program.test_rejection_history import rejection_history
from dan.model.correction_result import CorrectionResult
from dan.model.errors import RejectionHistoryError
from dan.model.order_intent import OrderIntent
from dan.model.rejection import Rejection


@pytest.mark.parametrize("case", ["identical", "changed-evidence", "changed-submission", "changed-intent", "new-revision"])
def test_record(rejection_history, tmp_path, case):
    store, reopen = rejection_history
    intent = OrderIntent("Fix the problem", "lib", "parent", ("dependency",))
    first = Rejection("part", "sub-1", "rev-1", ("review-a", "review-b"), "2026-01-01")
    assert store.record("part", first, intent=intent, team_root=tmp_path) is True
    candidate = {
        "identical": first,
        "changed-evidence": replace(first, evidence=("different",)),
        "changed-submission": replace(first, submission_id="sub-other"),
        "changed-intent": first,
        "new-revision": replace(first, revision="rev-2", submission_id="sub-2"),
    }[case]
    other_intent = replace(intent, goal="Different goal") if case == "changed-intent" else intent
    if case in {"changed-evidence", "changed-submission", "changed-intent"}:
        with pytest.raises(RejectionHistoryError):
            store.record("part", candidate, intent=other_intent, team_root=tmp_path)
    else:
        assert store.record("part", candidate, intent=other_intent, team_root=tmp_path) is (case == "new-revision")
    expected = (first, candidate) if case == "new-revision" else (first,)
    assert reopen().history("part", team_root=tmp_path) == expected


@pytest.mark.parametrize("scope", ["root", "team"])
def test_history(rejection_history, tmp_path, scope):
    store, reopen = rejection_history
    intent = OrderIntent("Keep original intent", "lib", None, ("a", "b"))
    first = Rejection("part", "sub-1", "rev-1", ("e1",), "2026-01-01", 1, "issue")
    second = Rejection("part-01", "sub-2", "rev-2", ("e2", "e3"), "2026-01-02", 2, "refer")
    other = Rejection("other", "sub-3", "rev-3", ("e4",), "2026-01-03")
    root, team = ("other", tmp_path) if scope == "root" else ("part", tmp_path / "other-team")
    assert store.record("part", first, intent=intent, team_root=tmp_path) is True
    assert store.record(root, other, intent=intent, team_root=team) is True
    assert store.record("part", second, intent=intent, team_root=tmp_path) is True
    assert reopen().history("part", team_root=tmp_path) == (first, second)
    assert reopen().history(root, team_root=team) == (other,)


@pytest.mark.parametrize("case", ["identical", "number", "successor", "disposition", "replay"])
def test_record_outcome(rejection_history, tmp_path, case):
    store, reopen = rejection_history
    rejection = Rejection("part", "sub-1", "rev-1", ("review",), "2026-01-01")
    intent = OrderIntent("Fix the problem", "lib", None, ())
    result = CorrectionResult(1, "part-01", "issue", False)
    assert store.record("part", rejection, intent=intent, team_root=tmp_path) is True
    assert store.record_outcome("part", "sub-1", result, team_root=tmp_path) is True
    candidate = {
        "identical": result,
        "number": replace(result, number=2),
        "successor": replace(result, successor="part-02"),
        "disposition": replace(result, disposition="refer"),
        "replay": replace(result, replay=True),
    }[case]
    if case == "identical":
        assert store.record_outcome("part", "sub-1", candidate, team_root=tmp_path) is False
    else:
        with pytest.raises(RejectionHistoryError):
            store.record_outcome("part", "sub-1", candidate, team_root=tmp_path)
    assert reopen().entry("part", "sub-1", team_root=tmp_path).outcome == result


@pytest.mark.parametrize("disposition", [None, "issue", "refer"])
def test_authorize(rejection_history, tmp_path, disposition):
    store, reopen = rejection_history
    rejection = Rejection("part", "sub-1", "rev-1", ("review",), "2026-01-01")
    intent = OrderIntent("Fix the problem", "lib", None, ())
    assert store.record("part", rejection, intent=intent, team_root=tmp_path) is True
    if disposition is not None:
        result = CorrectionResult(1, "part-01", disposition, False)
        assert store.record_outcome("part", "sub-1", result, team_root=tmp_path) is True
    args = dict(by="designer", at="2026-01-02", team_root=tmp_path)
    if disposition == "refer":
        assert store.authorize("part", "sub-1", **args) is True
        assert store.authorize("part", "sub-1", **args) is False
    else:
        with pytest.raises(RejectionHistoryError):
            store.authorize("part", "sub-1", **args)
    expected = ("designer", "2026-01-02") if disposition == "refer" else None
    assert reopen().entry("part", "sub-1", team_root=tmp_path).authorization == expected


@pytest.mark.parametrize("state", ["missing", "recorded", "outcome", "authorized"])
def test_entry(rejection_history, tmp_path, state):
    store, reopen = rejection_history
    intent = OrderIntent("Original goal", "lib", "parent", ("dep-a", "dep-b"))
    first = Rejection("part", "sub-1", "rev-1", ("review-a",), "2026-01-01", 1, "refer")
    result = CorrectionResult(1, "part-01", "refer", False)
    if state != "missing":
        assert store.record("part", first, intent=intent, team_root=tmp_path) is True
    if state in {"outcome", "authorized"}:
        assert store.record_outcome("part", "sub-1", result, team_root=tmp_path) is True
    if state == "authorized":
        assert store.authorize("part", "sub-1", by="designer", at="2026-01-02", team_root=tmp_path) is True
    entry = reopen().entry("part", "sub-1", team_root=tmp_path)
    if state == "missing":
        assert entry is None
        return
    assert entry.root == "part"
    assert entry.submission_id == "sub-1"
    assert entry.intent == intent
    assert entry.rejections == (first,)
    assert entry.outcome == (result if state in {"outcome", "authorized"} else None)
    assert entry.authorization == (("designer", "2026-01-02") if state == "authorized" else None)


@pytest.mark.parametrize("case", ["missing", "single", "several-submissions", "two-roots"])
def test_entry_for_order(rejection_history, tmp_path, case):
    store, reopen = rejection_history
    intent = OrderIntent("Original goal", "lib", "parent", ("dependency",))
    first = Rejection("part-01", "sub-1", "rev-1", ("review-1",), "2026-02-01")
    second = Rejection("part-01", "sub-2", "rev-2", ("review-2",), "2026-01-01")
    result = CorrectionResult(1, "part-02", "refer", False)
    if case != "missing":
        assert store.record("part", first, intent=intent, team_root=tmp_path) is True
    if case == "single":
        assert store.record_outcome("part", "sub-1", result, team_root=tmp_path) is True
        assert store.authorize("part", "sub-1", by="designer", at="2026-01-02", team_root=tmp_path) is True
    if case in {"several-submissions", "two-roots"}:
        root = "part" if case == "several-submissions" else "other"
        assert store.record(root, second, intent=intent, team_root=tmp_path) is True
        with pytest.raises(RejectionHistoryError):
            reopen().entry_for_order("part-01", team_root=tmp_path)
        return
    entry = reopen().entry_for_order("part-01", team_root=tmp_path)
    if case == "missing":
        assert entry is None
        return
    assert entry.root == "part"
    assert entry.submission_id == "sub-1"
    assert entry.intent == intent
    assert entry.rejections == (first,)
    assert entry.outcome == result
    assert entry.authorization == ("designer", "2026-01-02")
