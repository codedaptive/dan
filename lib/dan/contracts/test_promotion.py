# codechi:test rit
import pytest

from dan.model.policy_fault import PolicyFault


def test_evaluate(promotion_policy, promotion_case):
    case = promotion_case
    args = (case["transition"], case["parent"], case["revision"], case["scope"], case["policy"], case["results"])
    expected = case["expected"]
    if "rule" in expected:
        with pytest.raises(PolicyFault) as error:
            promotion_policy.evaluate(*args, revisions=case["revisions"])
        assert error.value.outcome == expected["rule"]
        if "reason_contains" in expected:
            assert expected["reason_contains"] in error.value.detail
        return
    answer = expected["answer"]
    result = promotion_policy.evaluate(*args, revisions=case["revisions"])
    assert result.eligible is answer["eligible"]
    assert result.requirements == tuple(item["requirement"] for item in answer["requirements"])
    assert result.missing == tuple(answer["missing"])
    assert result.failed == tuple(answer["failed"])
    assert result.held == tuple(answer["held"])
    assert result.stale == tuple(answer["stale"])
    assert result.reasons == tuple(tuple(item["alternatives"]) for item in answer["requirements"])
