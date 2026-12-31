from collections.abc import Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Protocol

from dan.adapters.ccwko_lib import CcwkoLib
from dan.model.close_disposition import CloseDisposition
from dan.model.correction_input import CorrectionInput
from dan.model.correction_result import CorrectionResult
from dan.model.feature import Feature
from dan.model.files import FilePath
from dan.model.lifecycle_fact import LifecycleFact
from dan.model.order_identity import OrderIdentity
from dan.model.order_state import OrderState
from dan.model.pending_cleanup import PendingCleanup
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.model.promotion import Evaluation
from dan.model.stored_results import StoredResults
from dan.ports.feature_policy import FeaturePolicy
from dan.ports.promotion import PromotionPolicy


class _CliPolicy(FeaturePolicy, PromotionPolicy, Protocol): ...


class CcwkoMixed:
    def __init__(self, cli: _CliPolicy, native: ModuleType) -> None:
        self.cli = cli
        self.native = CcwkoLib(native, feature_from_answer=Feature.from_answer,
                               pending_from_answer=PendingCleanup.from_answer,
                               evaluation_from_answer=Evaluation.from_answer, fault=PolicyFault)

    def evaluate(self, transition: str, parent: str, revision: str, scope: str,
                 policy: Mapping, results: Sequence[Mapping], *,
                 revisions: Mapping[str, str] | None = None, order: str | None = None,
                 store: FilePath | None = None) -> Evaluation:
        route = self.cli if order is not None and store is None else self.native
        return route.evaluate(transition, parent, revision, scope, policy, results,
                              revisions=revisions, order=order, store=store)

    def record_result(self, order: str, result: PolicyResult, *, store: FilePath | None = None) -> None:
        route = self.cli if store is None else self.native
        route.record_result(order, result, store=store)

    def stored_results(self, order: str, *, store: Path) -> StoredResults:
        return self.cli.stored_results(order, store=store)

    def correction(self, input: CorrectionInput) -> CorrectionResult:
        return self.cli.correction(input)

    def cut(self, child: str, *, store: FilePath, group: str | None, goal: str, done_when: str, at: str, actor: str,
            parent: str | None = None, depends_on: Sequence[str] = (), evidence: Sequence[str] = (),
            attempt_of: str | None = None, declared_paths: Sequence[str] = (),
            partners: Sequence[Mapping[str, str | None]] | None = None, folder: str | None = None) -> Mapping:
        OrderIdentity.require_group(group, parent)
        return self.native.cut(child, store=store, group=group, goal=goal, done_when=done_when, at=at, actor=actor,
                               parent=parent, depends_on=depends_on, evidence=evidence, attempt_of=attempt_of,
                               declared_paths=declared_paths, partners=partners, folder=folder)

    def order(self, order: str, *, store: FilePath) -> OrderIdentity | None:
        return self.cli.order(order, store=store)

    def order_state(self, order: str, *, store: FilePath) -> OrderState:
        return self.cli.order_state(order, store=store)

    def close_evidence(self, order: str, *, store: FilePath) -> tuple[str, ...]:
        return self.cli.close_evidence(order, store=store)

    def feature(self, parent: str, *, store: FilePath) -> Feature:
        return self.native.feature(parent, store=store)

    def add_dependency(self, child: str, producer: str, *, store: FilePath, at: str, actor: str,
                       evidence: Sequence[str] = ()) -> Mapping:
        return self.native.add_dependency(child, producer, store=store, at=at, actor=actor, evidence=evidence)

    def close(self, child: str, *, store: FilePath, at: str, actor: str, disposition: CloseDisposition,
              evidence: Sequence[str] = ()) -> Mapping:
        return self.cli.close(child, store=store, at=at, actor=actor, disposition=disposition, evidence=evidence)

    def report_join(self, order: str, *, store: FilePath, at: str, actor: str, revision: str,
                    set: str | None = None) -> Mapping:
        return self.native.join(order, store=store, at=at, actor=actor, revision=revision, set=set)

    def report_zone_test(self, order: str, *, store: FilePath, at: str, actor: str, revision: str) -> Mapping:
        return self.native.zone_test_pass(order, store=store, at=at, actor=actor, revision=revision)

    def report_push_verified(self, order: str, *, store: FilePath, at: str, actor: str, pushed: str,
                             remote: str) -> Mapping:
        return self.native.push_verified(order, store=store, at=at, actor=actor, pushed=pushed, remote=remote)

    def lifecycle_facts(self, order: str, *, store: FilePath) -> tuple[LifecycleFact, ...]:
        return self.cli.lifecycle_facts(order, store=store)

    def cleanup_pending(self, *, store: FilePath) -> tuple[PendingCleanup, ...]:
        return self.native.cleanup_pending(store=store)

    def cleanup_resolved(self, child: str, *, store: FilePath, at: str, actor: str,
                         evidence: Sequence[str] = ()) -> Mapping:
        return self.native.cleanup_resolved(child, store=store, at=at, actor=actor, evidence=evidence)
