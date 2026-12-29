# codechi:test rit
from pathlib import Path

import pytest

from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult


def test_evaluate(promotion_policy, promotion_case):
    policy, store, lifecycle = promotion_policy
    case = promotion_case
    if lifecycle is None and not any(step["operation"] in ("result", "evaluate") for step in case["request"]):
        pytest.skip("lifecycle-only fixture has no promotion operation")
    for step, expected in zip(case["request"], case["expected"], strict=True):
        operation = step["operation"]
        if operation == "result":
            result = PolicyResult(step["result_id"], step["name"], step["outcome"], step["revision"], step["scope"],
                                  step["at"], step["actor"], tuple(step["evidence"]), step.get("supersedes"))
            result_store = str(Path(store) / "missing") if step.get("missing_store") else store
            if "rule" in expected:
                with pytest.raises(PolicyFault) as error:
                    policy.record_result(step["id"], result, store=result_store)
                assert error.value.outcome == expected["rule"]
            else:
                assert policy.record_result(step["id"], result, store=result_store) is None
                if lifecycle is not None:
                    lifecycle(step, expected)
            continue
        if operation != "evaluate":
            if lifecycle is not None:
                lifecycle(step, expected)
            continue
        args = (step["transition"], step["parent"], step["revision"], step["scope"],
                step.get("policy", case["policy"]), [*case["results"], *step.get("results", [])])
        kwargs = {"revisions": step.get("revision_of", {}), "order": step.get("order"), "store": store}
        if "rule" in expected:
            with pytest.raises(PolicyFault) as error:
                policy.evaluate(*args, **kwargs)
            assert error.value.outcome == expected["rule"]
            if "reason_contains" in expected:
                assert expected["reason_contains"] in error.value.detail
            continue
        answer = expected["answer"]
        result = policy.evaluate(*args, **kwargs)
        assert result.eligible is answer["eligible"]
        assert result.state == answer.get("state")
        assert result.requirements == tuple(item["requirement"] for item in answer["requirements"])
        assert result.missing == tuple(answer["missing"])
        assert result.failed == tuple(answer["failed"])
        assert result.held == tuple(answer["held"])
        assert result.stale == tuple(answer["stale"])
        assert result.reasons == tuple(tuple(item["alternatives"]) for item in answer["requirements"])
