import json
from collections.abc import Iterable, Mapping, Sequence

from dan.fakes.promotion_cases import promotion_cases
from dan.model.policy_fault import PolicyFault
from dan.model.promotion import Evaluation


def _key(transition, parent, revision, scope, policy, results, revisions):
    return (transition, parent, revision, scope, json.dumps(policy, sort_keys=True),
            json.dumps(list(results), sort_keys=True), json.dumps(revisions or {}, sort_keys=True))


class FakePolicy:
    def __init__(self, fixtures: Iterable[dict]) -> None:
        self._table = {
            _key(case["transition"], case["parent"], case["revision"], case["scope"],
                 case["policy"], case["results"], case["revisions"]): case["expected"]
            for fixture in fixtures for case in promotion_cases(fixture)
            if case["order"] is None
        }

    def evaluate(self, transition: str, parent: str, revision: str, scope: str,
                 policy: Mapping, results: Sequence[Mapping], *,
                 revisions: Mapping[str, str] | None = None) -> Evaluation:
        expected = self._table.get(_key(transition, parent, revision, scope, policy, results, revisions))
        if expected is None:
            raise PolicyFault("no-fixture")
        if "rule" in expected:
            raise PolicyFault(expected["rule"], expected.get("reason_contains", ""))
        return Evaluation.from_answer(expected["answer"])
