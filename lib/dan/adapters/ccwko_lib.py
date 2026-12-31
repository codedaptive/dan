import json
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from dan.model.files import FilePath


class CcwkoLib:
    def __init__(self, native: Any, *, feature_from_answer: Callable[[dict], Any],
                 pending_from_answer: Callable[[dict], Any], evaluation_from_answer: Callable[[dict], Any],
                 fault: Callable[[str, str], Exception]) -> None:
        self.native, self.fault = native, fault
        self.feature_from_answer = feature_from_answer
        self.pending_from_answer = pending_from_answer
        self.evaluation_from_answer = evaluation_from_answer

    def evaluate(self, transition: str, parent: str, revision: str, scope: str,
                 policy: Mapping, results: Sequence[Mapping], *,
                 revisions: Mapping[str, str] | None = None, order: str | None = None,
                 store: FilePath | None = None) -> Any:
        if order is not None:
            self._store(store, "an order needs an explicit store")
        return self.evaluation_from_answer(self._call(
            "evaluate", promotion=True, transition=transition, parent=parent, revision=revision, scope=scope,
            policy_json=json.dumps(policy), results_json=json.dumps(list(results)),
            revision_of=None if revisions is None else dict(revisions), order=order,
            store=None if store is None else str(store)))

    def record_result(self, order: str, result: Any, *, store: FilePath | None = None) -> None:
        self._call("record_result", self._store(store, "recording a result needs an explicit store"), order,
                   promotion=True, result_id=result.id, name=result.name, outcome=result.outcome,
                   revision=result.revision, scope=result.scope, at=result.at, actor=result.actor,
                   evidence=result.evidence, supersedes=result.supersedes)

    def cut(self, child: str, *, store: FilePath, group: str | None, goal: str, done_when: str, at: str, actor: str,
            parent: str | None = None, depends_on: Sequence[str] = (), evidence: Sequence[str] = (),
            attempt_of: str | None = None, declared_paths: Sequence[str] = (),
            partners: Sequence[Mapping[str, str | None]] | None = None, folder: str | None = None) -> Mapping:
        return self._call("cut", self._store(store), child, group=group, goal=goal, done_when=done_when, parent=parent,
                          dependencies=depends_on, at=at, actor=actor, evidence=evidence, attempt_of=attempt_of,
                          declared_paths=declared_paths, partners=partners, folder=folder)

    def join(self, child: str, *, store: FilePath, revision: str, at: str, actor: str,
             set: str | None = None, evidence: Sequence[str] = ()) -> Mapping:
        return self._call("join", self._store(store), child, revision=revision, set=set, at=at, actor=actor,
                          evidence=evidence)

    def zone_test_pass(self, child: str, *, store: FilePath, revision: str, at: str, actor: str,
                       outcome: str = "passed", evidence: Sequence[str] = ()) -> Mapping:
        return self._call("zone_test_pass", self._store(store), child, revision=revision, outcome=outcome, at=at,
                          actor=actor, evidence=evidence)

    def push_verified(self, child: str, *, store: FilePath, pushed: str, remote: str, at: str, actor: str,
                      evidence: Sequence[str] = ()) -> Mapping:
        return self._call("push_verified", self._store(store), child, pushed=pushed, remote=remote, at=at, actor=actor,
                          evidence=evidence)

    def close(self, child: str, *, store: FilePath, at: str, actor: str, evidence: Sequence[str] = (),
              clean_failed: str | None = None, removed: bool = False, kept: Sequence[str] = ()) -> Mapping:
        disposition: dict[str, Any] = {}
        if removed:
            disposition["removed"] = removed
        if kept:
            disposition["kept"] = kept
        if clean_failed is not None:
            disposition["clean_failed"] = clean_failed
        return self._call("close", self._store(store), child, at=at, actor=actor, evidence=evidence, **disposition)

    def cleanup_pending(self, *, store: FilePath) -> Any:
        return self.pending_from_answer({"pending": self._call("cleanup_pending", self._store(store))})

    def cleanup_resolved(self, child: str, *, store: FilePath, at: str, actor: str,
                         evidence: Sequence[str] = ()) -> Mapping:
        return self._call("cleanup_resolved", self._store(store), child, at=at, actor=actor, evidence=evidence)

    def open_orders(self, *, store: FilePath) -> Sequence[Mapping]:
        return self._call("open_orders", self._store(store))

    def show(self, child: str, *, store: FilePath) -> Mapping:
        return self._call("show", self._store(store), child)

    def feature(self, parent: str, *, store: FilePath) -> Any:
        return self.feature_from_answer(self._call("feature", self._store(store), parent))

    def add_dependency(self, child: str, producer: str, *, store: FilePath, at: str, actor: str,
                       evidence: Sequence[str] = ()) -> Mapping:
        return self._call("add_dependency", self._store(store), child, producer, at=at, actor=actor, evidence=evidence)

    def correction(self, input_json: str) -> Mapping:
        return self._call("correction", input_json)

    def _store(self, store: FilePath | None, reason: str = "an explicit store is required") -> str:
        if store is None:
            raise self.fault("exit 2", reason)
        return str(store)

    def _call(self, method: str, *args: Any, promotion: bool = False, **kwargs: Any) -> Any:
        try:
            return getattr(self.native, method)(*args, **kwargs)
        except self.native.RuleError as error:
            raise self.fault(error.rule, error.reason) from error
        except self.native.NotFoundError as error:
            raise self.fault("exit 4", error.reason) from error
        except self.native.UsageError as error:
            raise self.fault("exit 2", error.reason) from error
        except self.native.StoreError as error:
            raise self.fault("exit 5" if promotion else error.kind, error.reason) from error
