# codechi:test zit
from dataclasses import replace

import pytest

from dan.model.correction_result import CorrectionResult
from dan.model.errors import RejectionHistoryError
from dan.model.order_intent import OrderIntent
from dan.model.rejection import Rejection

pytest_plugins = ["dan.contracts.program.test_rejection_history"]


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


@pytest.mark.parametrize("state", ["missing", "recorded", "outcome", "authorized", "consumed"])
def test_entry(rejection_history, tmp_path, state):
    store, reopen = rejection_history
    intent = OrderIntent("Original goal", "lib", "parent", ("dep-a", "dep-b"))
    first = Rejection("part", "sub-1", "rev-1", ("review-a",), "2026-01-01", 1, "refer")
    result = CorrectionResult(1, "part-01", "refer", False)
    if state != "missing":
        assert store.record("part", first, intent=intent, team_root=tmp_path) is True
    if state in {"outcome", "authorized", "consumed"}:
        assert store.record_outcome("part", "sub-1", result, team_root=tmp_path) is True
    if state in {"authorized", "consumed"}:
        assert store.authorize("part", "sub-1", by="designer", at="2026-01-02", team_root=tmp_path) is True
    if state == "consumed":
        assert store.consume("part", "sub-1", successor="part-01", team_root=tmp_path) is True
    entry = reopen().entry("part", "sub-1", team_root=tmp_path)
    if state == "missing":
        assert entry is None
        return
    assert entry.root == "part"
    assert entry.submission_id == "sub-1"
    assert entry.intent == intent
    assert entry.rejections == (first,)
    assert entry.outcome == (result if state in {"outcome", "authorized", "consumed"} else None)
    assert entry.authorization == (("designer", "2026-01-02") if state in {"authorized", "consumed"} else None)
    assert entry.consumed_by == ("part-01" if state == "consumed" else None)


@pytest.mark.parametrize(
    ("states", "successor", "match", "named", "two_roots"),
    [
        ((), None, None, ("part-01", "none recorded"), False),
        (("unauthorized",), None, None, ("sub-1",), False),
        (("consumed",), None, None, ("sub-1",), False),
        (("consumed",), "next-2", None, ("sub-1",), False),
        (("consumed",), "next-1", 1, (), False),
        (("issue",), None, 1, (), False),
        (("issue",), "next-1", 1, (), False),
        (("refer",), None, 1, (), False),
        (("issue", "refer"), None, None, ("sub-1", "sub-2"), False),
        (("issue", "issue"), None, None, ("sub-1", "sub-2"), True),
        (("unauthorized", "issue", "consumed"), None, 2, (), False),
    ],
    ids=["none", "unauthorized", "consumed", "different-successor", "same-successor",
         "issue", "unconsumed-retry", "authorized-refer", "multiple", "multiple-roots", "one-eligible"],
)
def test_entry_for_order(rejection_history, tmp_path, states, successor, match, named, two_roots):
    store, reopen = rejection_history
    intent = OrderIntent("Original goal", "lib", "parent", ("dependency",))
    for index, state in enumerate(states, 1):
        root = "other" if two_roots and index == 2 else "part"
        submission = f"sub-{index}"
        rejection = Rejection("part-01", submission, f"rev-{index}", ("review",), "2026-01-01")
        disposition = "refer" if state in {"refer", "unauthorized"} else "issue"
        assert store.record(root, rejection, intent=intent, team_root=tmp_path) is True
        result = CorrectionResult(index, f"next-{index}", disposition, False)
        assert store.record_outcome(root, submission, result, team_root=tmp_path) is True
        if state == "refer":
            assert store.authorize(root, submission, by="designer", at="2026-01-02", team_root=tmp_path) is True
        if state == "consumed":
            assert store.consume(root, submission, successor=f"next-{index}", team_root=tmp_path) is True
    kwargs = {"team_root": tmp_path}
    if successor is not None:
        kwargs["successor"] = successor
    if match is None:
        with pytest.raises(RejectionHistoryError) as error:
            reopen().entry_for_order("part-01", **kwargs)
        for name in named:
            assert name in str(error.value)
        return
    entry = reopen().entry_for_order("part-01", **kwargs)
    state = states[match - 1]
    assert entry.root == "part"
    assert entry.submission_id == f"sub-{match}"
    assert entry.intent == intent
    assert entry.rejections == (Rejection("part-01", f"sub-{match}", f"rev-{match}",
                                          ("review",), "2026-01-01"),)
    assert entry.outcome == CorrectionResult(match, f"next-{match}", "refer" if state == "refer" else "issue", False)
    assert entry.authorization == (("designer", "2026-01-02") if state == "refer" else None)
    assert entry.consumed_by == (f"next-{match}" if state == "consumed" else None)
    if state == "issue" and successor is not None:
        assert reopen().consume("part", entry.submission_id, successor=successor, team_root=tmp_path) is True
        assert reopen().entry("part", entry.submission_id, team_root=tmp_path).consumed_by == successor


@pytest.mark.parametrize("case", ["issue-repeat", "refer-repeat", "conflict", "no-outcome", "unauthorized-refer"])
def test_consume(rejection_history, tmp_path, case):
    store, reopen = rejection_history
    intent = OrderIntent("Original goal", "lib", None, ())
    rejection = Rejection("part", "sub-1", "rev-1", ("review",), "2026-01-01")
    assert store.record("part", rejection, intent=intent, team_root=tmp_path) is True
    if case != "no-outcome":
        disposition = "refer" if case in {"refer-repeat", "unauthorized-refer"} else "issue"
        result = CorrectionResult(1, "part-01", disposition, False)
        assert store.record_outcome("part", "sub-1", result, team_root=tmp_path) is True
    if case == "refer-repeat":
        assert store.authorize("part", "sub-1", by="designer", at="2026-01-02", team_root=tmp_path) is True
    if case in {"no-outcome", "unauthorized-refer"}:
        with pytest.raises(RejectionHistoryError):
            store.consume("part", "sub-1", successor="part-01", team_root=tmp_path)
        assert reopen().entry("part", "sub-1", team_root=tmp_path).consumed_by is None
        return
    assert store.consume("part", "sub-1", successor="part-01", team_root=tmp_path) is True
    if case == "conflict":
        with pytest.raises(RejectionHistoryError):
            reopen().consume("part", "sub-1", successor="part-02", team_root=tmp_path)
    else:
        assert reopen().consume("part", "sub-1", successor="part-01", team_root=tmp_path) is False
    assert reopen().entry("part", "sub-1", team_root=tmp_path).consumed_by == "part-01"
