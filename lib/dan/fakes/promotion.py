import json
from collections.abc import Iterable, Mapping, Sequence

from dan.fakes.promotion_cases import promotion_cases
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.model.promotion import Evaluation


def _evaluation_key(transition, parent, revision, scope, policy, results, revisions, order, stored):
    return json.dumps(["evaluate", transition, parent, revision, scope, policy, list(results), revisions or {},
                       order, stored], sort_keys=True)


def _result_key(order, result, stored):
    return json.dumps(["result", order, result, stored], sort_keys=True)


def _case_key(case):
    if case["operation"] == "result":
        return _result_key(case["order"], case["result"], case["stored"])
    return _evaluation_key(case["transition"], case["parent"], case["revision"], case["scope"], case["policy"],
                           case["results"], case["revisions"], case["order"], case["stored"])


class FakePolicy:
    def __init__(self, fixtures: Iterable[dict]) -> None:
        self._table = {_case_key(case): case["expected"]
                       for fixture in fixtures for case in promotion_cases(fixture)}
        self._stored: dict[tuple[str | None, str | None], list[dict]] = {}

    def evaluate(self, transition: str, parent: str, revision: str, scope: str,
                 policy: Mapping, results: Sequence[Mapping], *,
                 revisions: Mapping[str, str] | None = None, order: str | None = None,
                 store: str | None = None) -> Evaluation:
        key = _evaluation_key(transition, parent, revision, scope, policy, results, revisions, order,
                              self._stored.get((store, order), []))
        return Evaluation.from_answer(self._expected(key)["answer"])

    def record_result(self, order: str, result: PolicyResult, *, store: str | None = None) -> None:
        stored = self._stored.setdefault((store, order), [])
        entry = result.to_json()
        self._expected(_result_key(order, entry, stored))
        stored.append(entry)

    def _expected(self, key: str) -> dict:
        expected = self._table.get(key)
        if expected is None:
            raise PolicyFault("no-fixture")
        if "rule" in expected:
            raise PolicyFault(expected["rule"], expected.get("reason_contains", ""))
        return expected
