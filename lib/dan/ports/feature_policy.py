from collections.abc import Mapping, Sequence
from typing import Protocol

from dan.model.close_disposition import CloseDisposition
from dan.model.feature import Feature
from dan.model.files import FilePath
from dan.model.lifecycle_fact import LifecycleFact
from dan.model.order_identity import OrderIdentity
from dan.model.order_state import OrderState
from dan.model.pending_cleanup import PendingCleanup


class FeaturePolicy(Protocol):
    def cut(self, child: str, *, store: FilePath, group: str | None, goal: str, done_when: str, at: str, actor: str,
            parent: str | None = None, depends_on: Sequence[str] = (),
            evidence: Sequence[str] = (), attempt_of: str | None = None) -> Mapping: ...

    def order(self, order: str, *, store: FilePath) -> OrderIdentity | None: ...

    def order_state(self, order: str, *, store: FilePath) -> OrderState: ...

    def close_evidence(self, order: str, *, store: FilePath) -> tuple[str, ...]: ...

    def feature(self, parent: str, *, store: FilePath) -> Feature: ...

    def add_dependency(self, child: str, producer: str, *, store: FilePath, at: str, actor: str,
                       evidence: Sequence[str] = ()) -> Mapping: ...

    def close(self, child: str, *, store: FilePath, at: str, actor: str, disposition: CloseDisposition,
              evidence: Sequence[str] = ()) -> Mapping: ...

    def report_join(self, order: str, *, store: FilePath, at: str, actor: str, revision: str,
                    set: str | None = None) -> Mapping: ...

    def report_zone_test(self, order: str, *, store: FilePath, at: str, actor: str, revision: str) -> Mapping: ...

    def report_push_verified(self, order: str, *, store: FilePath, at: str, actor: str, pushed: str,
                             remote: str) -> Mapping: ...

    def lifecycle_facts(self, order: str, *, store: FilePath) -> tuple[LifecycleFact, ...]: ...

    def cleanup_pending(self, *, store: FilePath) -> tuple[PendingCleanup, ...]: ...

    def cleanup_resolved(self, child: str, *, store: FilePath, at: str, actor: str,
                         evidence: Sequence[str] = ()) -> Mapping: ...
