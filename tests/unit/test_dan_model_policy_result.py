# codechi:test zut
import pytest

from dan.model.policy_result import PolicyResult


@pytest.mark.parametrize("outcome,supersedes,expected,keys", [
    pytest.param("held", "review-1", {
        "id": "review-2", "name": "approval", "outcome": "held", "revision": "C1", "scope": "lib",
        "at": "2026-12-26T10:00:00Z", "actor": "kong", "evidence": ["review", "fix"],
        "supersedes": "review-1",
    }, ["id", "name", "outcome", "revision", "scope", "at", "actor", "evidence", "supersedes"], id="held-supersedes"),
    pytest.param("pass", None, {
        "id": "review-2", "name": "approval", "outcome": "pass", "revision": "C1", "scope": "lib",
        "at": "2026-12-26T10:00:00Z", "actor": "kong", "evidence": ["review", "fix"],
    }, ["id", "name", "outcome", "revision", "scope", "at", "actor", "evidence"], id="without-supersedes"),
])
def test_to_json(outcome, supersedes, expected, keys):
    result = PolicyResult("review-2", "approval", outcome, "C1", "lib", "2026-12-26T10:00:00Z",
                          "kong", ("review", "fix"), supersedes=supersedes).to_json()
    assert result == expected
    assert list(result) == keys
