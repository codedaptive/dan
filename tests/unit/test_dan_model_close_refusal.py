from importlib import import_module

import pytest

from dan.model.policy_result import PolicyResult
from dan.model.stored_results import StoredResults


@pytest.mark.parametrize("evidence,state,entries,expected", [
    pytest.param(("zone", "push"), "results", (("zone", "zone-test", "pass", "r1", None),
                 ("push", "push-verified", "pass", "r1", None)), None, id="valid"),
    pytest.param(("zone", "missing"), "results", (("zone", "zone-test", "pass", "r1", None),
                 ("push", "push-verified", "pass", "r1", None)), "close-evidence-unresolved", id="missing-id"),
    pytest.param(("zone", "push"), "results", (("zone", "zone-test", "fail", "r1", None),
                 ("push", "push-verified", "pass", "r1", None)), "close-evidence-failed", id="zone-fail"),
    pytest.param(("zone", "push"), "results", (("zone", "zone-test", "pass", "r1", None),
                 ("push", "push-verified", "fail", "r1", None)), "close-evidence-failed", id="push-fail"),
    pytest.param(("zone", "push"), "results", (("zone", "zone-test", "held", "r1", None),
                 ("push", "push-verified", "pass", "r1", None)), "close-evidence-failed", id="held"),
    pytest.param(("zone", "push"), "results", (("zone", "zone-test", "pass", "r1", None),
                 ("push", "approval", "pass", "r1", None)), "close-evidence-kind", id="wrong-kind"),
    pytest.param(("zone",), "results", (("zone", "zone-test", "pass", "r1", None),),
                 "close-evidence-kind", id="missing-pair"),
    pytest.param(("zone", "push"), "results", (("zone", "zone-test", "pass", "r1", None),
                 ("push", "push-verified", "pass", "r2", None)), "close-evidence-revision", id="revision"),
    pytest.param(("zone", "push"), "results", (("zone", "zone-test", "pass", "r1", None),
                 ("push", "push-verified", "pass", "r1", None),
                 ("new", "zone-test", "pass", "r1", "zone")), "close-evidence-superseded", id="superseded"),
    pytest.param(("zone", "push"), "empty", (), "close-evidence-unresolved", id="empty"),
    pytest.param(("zone", "push"), "absent-order", (), "close-order-unreadable", id="absent-order"),
    pytest.param(("zone", "push"), "missing-store", (), "close-order-unreadable", id="missing-store"),
    pytest.param(("zone", "push"), "malformed", (), "close-order-unreadable", id="malformed"),
])
def test_close_refusal(evidence, state, entries, expected):
    close_refusal = import_module("dan.model.close_refusal").close_refusal
    results = tuple(PolicyResult(result_id, kind, outcome, revision, "lib", "2026-12-26T09:03:00Z",
                                 "dan", ("proof",), supersedes)
                    for result_id, kind, outcome, revision, supersedes in entries)
    assert close_refusal(evidence, StoredResults(state, results)) == expected
