import json
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from dan.fakes.promotion_cases import promotion_cases
from dan.model.close_disposition import CloseDisposition
from dan.model.close_refusal import close_refusal
from dan.model.correction_input import CorrectionInput
from dan.model.correction_result import CorrectionResult
from dan.model.feature import Feature
from dan.model.files import FilePath
from dan.model.lifecycle_fact import LifecycleFact
from dan.model.order_identity import OrderIdentity
from dan.model.order_state import OrderState
from dan.model.parse_close_evidence import parse_close_evidence
from dan.model.parse_order_state import parse_order_state
from dan.model.pending_cleanup import PendingCleanup
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.model.promotion import Evaluation
from dan.model.stored_results import StoredResults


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


def _correction_key(value: Mapping) -> str:
    return json.dumps(["correction", value], sort_keys=True)


def _history_key(store: FilePath | None, order: str | None) -> tuple[str | None, str | None]:
    return None if store is None else str(store), order


def _call_key(call: Mapping) -> str:
    return json.dumps({name: value for name, value in call.items() if value not in (None, False, [], ())},
                      sort_keys=True)


class FakePolicy:
    def __init__(self, fixtures: Iterable[dict], *, stores: Iterable[Path] = ()) -> None:
        fixtures = list(fixtures)
        self._stores = {str(store) for store in stores}
        self._table = {_case_key(case): case["expected"]
                       for fixture in fixtures for case in promotion_cases(fixture)}
        self._table.update({_correction_key(step["input"]): expected for fixture in fixtures
                            for step, expected in zip(fixture["request"], fixture["expected"])
                            if step["operation"] == "correction"})
        self._stored: dict[tuple[str | None, str | None], list[dict]] = {}
        self._orders: set[tuple[str | None, str | None]] = set()
        self._facts: dict[tuple[str | None, str | None], list[LifecycleFact]] = {}
        self._calls: dict[str, list[dict]] = {}
        for fixture in fixtures:
            for case in promotion_cases(fixture, lifecycle=True):
                self._calls.setdefault(_call_key(case["call"]), []).append(case["expected"])
            for step, expected in zip(fixture["request"], fixture["expected"]):
                if step["operation"] == "order":
                    self._calls.setdefault(_call_key(step), []).append(expected)

    def evaluate(self, transition: str, parent: str, revision: str, scope: str,
                 policy: Mapping, results: Sequence[Mapping], *,
                 revisions: Mapping[str, str] | None = None, order: str | None = None,
                 store: FilePath | None = None) -> Evaluation:
        key = _evaluation_key(transition, parent, revision, scope, policy, results, revisions, order,
                              self._stored.get(_history_key(store, order), []))
        return Evaluation.from_answer(self._expected(key)["answer"])

    def record_result(self, order: str, result: PolicyResult, *, store: FilePath | None = None) -> None:
        stored = self._stored.setdefault(_history_key(store, order), [])
        entry = result.to_json()
        self._expected(_result_key(order, entry, stored))
        stored.append(entry)
        self._orders.add(_history_key(store, order))

    def stored_results(self, order: str, *, store: FilePath) -> StoredResults:
        key = _history_key(store, order)
        if key in self._orders:
            results = tuple(map(PolicyResult.from_json, self._stored.get(key, [])))
            return StoredResults("results" if results else "empty", results)
        if key[0] in self._stores or any(place == key[0] for place, _ in self._orders):
            return StoredResults("absent-order", detail=f"order not found: {order}")
        return StoredResults("missing-store", detail=f"no store folder: {store}")

    def correction(self, input: CorrectionInput) -> CorrectionResult:
        return CorrectionResult.from_answer(self._expected(_correction_key(input.to_json()))["answer"])

    def _expected(self, key: str) -> dict:
        expected = self._table.get(key)
        if expected is None:
            raise PolicyFault("no-fixture")
        if "rule" in expected:
            raise PolicyFault(expected["rule"], expected.get("reason_contains", ""))
        return expected

    def cut(self, child: str, *, store: FilePath, group: str | None, goal: str, done_when: str, at: str, actor: str,
            parent: str | None = None, depends_on: Sequence[str] = (),
            evidence: Sequence[str] = (), attempt_of: str | None = None) -> dict:
        OrderIdentity.require_group(group, parent)
        if group is None and _history_key(store, child) in self._orders:
            raise PolicyFault("record-exists")
        record = self._replay("cut", id=child, parent=parent, group=group, goal=goal, done_when=done_when,
                              depends_on=depends_on, at=at, actor=actor, evidence=evidence,
                              attempt_of=attempt_of)["record"]
        self._orders.add(_history_key(store, child))
        return record

    def order(self, order: str, *, store: FilePath) -> OrderIdentity | None:
        record = self._replay("order", id=order)["record"]
        return None if record is None else OrderIdentity.from_answer(record)

    def order_state(self, order: str, *, store: FilePath) -> OrderState:
        record = self._replay("order", id=order)["record"]
        return "absent" if record is None else parse_order_state(record)

    def close_evidence(self, order: str, *, store: FilePath) -> tuple[str, ...]:
        return parse_close_evidence(self._replay("order", id=order)["record"])

    def lifecycle_facts(self, order: str, *, store: FilePath) -> tuple[LifecycleFact, ...]:
        key = _history_key(store, order)
        if key not in self._orders:
            raise PolicyFault("absent")
        return tuple(self._facts.get(key, ()))

    def report_join(self, order: str, *, store: FilePath, at: str, actor: str, revision: str,
                    set: str | None = None) -> dict:
        return self._report(order, store, LifecycleFact(kind="join", revision=revision, set=set),
                            at=at, actor=actor, revision=revision, set=set)

    def report_zone_test(self, order: str, *, store: FilePath, at: str, actor: str, revision: str) -> dict:
        return self._report(order, store, LifecycleFact(kind="zone-test-pass", revision=revision, outcome="passed"),
                            at=at, actor=actor, revision=revision)

    def report_push_verified(self, order: str, *, store: FilePath, at: str, actor: str, pushed: str,
                             remote: str) -> dict:
        return self._report(order, store, LifecycleFact(kind="push-verified", pushed=pushed, remote=remote),
                            at=at, actor=actor, pushed=pushed, remote=remote)

    def _report(self, order: str, store: FilePath, fact: LifecycleFact, *, at: str, actor: str,
                **arguments: object) -> dict:
        if not at or not actor:
            raise PolicyFault("evidence-missing", "the report has no time or no actor")
        record = self._replay(fact.kind, id=order, at=at, actor=actor, **arguments)["record"]
        self._facts.setdefault(_history_key(store, order), []).append(fact)
        return record

    def feature(self, parent: str, *, store: FilePath) -> Feature:
        return Feature.from_answer(self._replay("feature", parent=parent)["answer"])

    def add_dependency(self, child: str, producer: str, *, store: FilePath, at: str, actor: str,
                       evidence: Sequence[str] = ()) -> dict:
        return self._replay("add-dependency", id=child, depends_on=producer, at=at, actor=actor,
                            evidence=evidence)["record"]

    def close(self, child: str, *, store: FilePath, at: str, actor: str, disposition: CloseDisposition,
              evidence: Sequence[str] = ()) -> dict:
        if refusal := close_refusal(evidence, self.stored_results(child, store=store)):
            raise PolicyFault(refusal)
        return self._replay("close", id=child, at=at, actor=actor, evidence=evidence,
                            clean_failed=disposition.error or None, removed=disposition.kind == "removed",
                            kept=disposition.kept)["record"]

    def cleanup_pending(self, *, store: FilePath) -> tuple[PendingCleanup, ...]:
        return PendingCleanup.from_answer(self._replay("cleanup-pending")["answer"])

    def cleanup_resolved(self, child: str, *, store: FilePath, at: str, actor: str,
                         evidence: Sequence[str] = ()) -> dict:
        return self._replay("cleanup-resolved", id=child, at=at, actor=actor, evidence=evidence)["record"]

    def _replay(self, operation: str, **arguments: object) -> dict:
        answers = self._calls.get(_call_key({"operation": operation, **arguments}))
        if answers is None:
            raise PolicyFault("no-fixture")
        expected = answers.pop(0) if len(answers) > 1 else answers[0]
        code = expected.get("rule") or expected.get("error")
        if code:
            raise PolicyFault(code, expected.get("reason_contains", ""))
        return expected
