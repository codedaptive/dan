import errno
import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TypeVar

from dan.model.close_disposition import CloseDisposition
from dan.model.close_refusal import close_refusal
from dan.model.correction_input import CorrectionInput
from dan.model.correction_result import CorrectionResult
from dan.model.errors import ProcessError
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
from dan.model.process import Result
from dan.model.promotion import Evaluation
from dan.model.stored_results import StoredResults
from dan.ports.files import Files
from dan.ports.proc import Proc

_T = TypeVar("_T")


def _answer(result: Result, exit_only: tuple[int, ...]) -> dict:
    try:
        answer = json.loads(result.stdout)
    except ValueError:
        answer = None
    exit_fault = f"exit {result.returncode}" if result.returncode else None
    if result.returncode in exit_only or not isinstance(answer, dict):
        raise PolicyFault(exit_fault or "unreadable-json")
    if exit_fault is None and answer.get("ok") is True:
        return answer
    for code in (answer.get("rule"), answer.get("error")):
        if isinstance(code, str) and code.strip():
            raise PolicyFault(code)
    raise PolicyFault(exit_fault or "ok-false")


def _record(answer: dict) -> dict:
    record = answer.get("record")
    if not isinstance(record, dict):
        raise PolicyFault("unreadable-json")
    return record


def _repeated(flag: str, values: Sequence[str]) -> list[str]:
    return [word for value in values for word in (flag, value)]


def _revision_words(revisions: Mapping[str, str] | None) -> list[str]:
    return _repeated("--revision-of", [f"{name}={revision}" for name, revision in (revisions or {}).items()])


class Ccwko:
    def __init__(self, proc: Proc, files: Files, binary: str) -> None:
        self.proc, self.files, self.binary = proc, files, binary

    def evaluate(self, transition: str, parent: str, revision: str, scope: str,
                 policy: Mapping, results: Sequence[Mapping], *,
                 revisions: Mapping[str, str] | None = None, order: str | None = None,
                 store: FilePath | None = None) -> Evaluation:
        folder = self.files.temporary_folder(prefix="ccwko-")
        try:
            policy_path = Path(folder) / "policy.json"
            results_path = Path(folder) / "results.json"
            self.files.write_text(policy_path, json.dumps(policy))
            self.files.write_text(results_path, json.dumps(list(results)))
            words = ["evaluate", "--transition", transition, "--parent", parent, "--revision", revision]
            words.extend(_revision_words(revisions))
            words.extend(["--scope", scope, "--policy", str(policy_path), "--results", str(results_path)])
            if order is not None:
                words.extend(["--order", order])
            return self._ask_promotion(words, store, Evaluation.from_answer)
        finally:
            self.files.discard_folder(folder)

    def record_result(self, order: str, result: PolicyResult, *, store: FilePath | None = None) -> None:
        words = ["result", order, "--result-id", result.id, "--name", result.name, "--outcome", result.outcome,
                 "--revision", result.revision, "--scope", result.scope, "--at", result.at, "--actor", result.actor,
                 *_repeated("--evidence", result.evidence)]
        if result.supersedes is not None:
            words.extend(["--supersedes", result.supersedes])
        self._ask_promotion(words, store, lambda answer: None)

    def correction(self, input: CorrectionInput) -> CorrectionResult:
        folder = self.files.temporary_folder(prefix="ccwko-")
        try:
            path = Path(folder) / "input.json"
            self.files.write_text(path, json.dumps(input.to_json()))
            return self._ask_promotion(["correction", "--input", str(path)], None, CorrectionResult.from_answer)
        finally:
            self.files.discard_folder(folder)

    def cut(self, child: str, *, store: FilePath, group: str | None, goal: str, done_when: str, at: str, actor: str,
            parent: str | None = None, depends_on: Sequence[str] = (),
            evidence: Sequence[str] = (), attempt_of: str | None = None) -> dict:
        OrderIdentity.require_group(group, parent)
        words = ["cut", child, *([] if group is None else ["--group", group]), "--goal", goal,
                 "--done-when", done_when]
        if parent is not None:
            words.extend(["--parent", parent])
        if attempt_of is not None:
            words.extend(["--attempt-of", attempt_of])
        words.extend(_repeated("--depends-on", depends_on))
        return self._change(words, store, at, actor, evidence)

    def order(self, order: str, *, store: FilePath) -> OrderIdentity | None:
        return self._ask(["show", order, "--store", str(store), "--json"],
                         lambda answer: OrderIdentity.from_answer(_record(answer)), absent=(4, "not-found"))

    def order_state(self, order: str, *, store: FilePath) -> OrderState:
        return self._ask(["show", order, "--store", str(store), "--json"],
                         lambda answer: parse_order_state(_record(answer)), absent=(4, "not-found")) or "absent"

    def close_evidence(self, order: str, *, store: FilePath) -> tuple[str, ...]:
        return parse_close_evidence(self._ask(["show", order, "--store", str(store), "--json"], _record,
                                              absent=(4, "not-found")))

    def lifecycle_facts(self, order: str, *, store: FilePath) -> tuple[LifecycleFact, ...]:
        return LifecycleFact.from_history(self._ask(["show", order, "--store", str(store), "--json"], _record,
                                                    absent=(4, "not-found")))

    def report_join(self, order: str, *, store: FilePath, at: str, actor: str, revision: str,
                    set: str | None = None) -> dict:
        joined = [] if set is None else ["--set", set]
        return self._change(["join", order, "--revision", revision, *joined], store, at, actor, ())

    def report_zone_test(self, order: str, *, store: FilePath, at: str, actor: str, revision: str) -> dict:
        return self._change(["zone-test-pass", order, "--revision", revision, "--outcome", "passed"],
                            store, at, actor, ())

    def report_push_verified(self, order: str, *, store: FilePath, at: str, actor: str, pushed: str,
                             remote: str) -> dict:
        return self._change(["push-verified", order, "--pushed", pushed, "--remote", remote], store, at, actor, ())

    def stored_results(self, order: str, *, store: FilePath) -> StoredResults:
        try:
            self.files.info(store)
        except OSError as error:
            if error.errno == errno.ENOENT:
                return StoredResults("missing-store", detail=f"no store folder: {store}")
        stored = self._ask(["show", order, "--store", str(store), "--json"],
                           lambda answer: StoredResults.from_record(_record(answer)), absent=(4, "not-found"),
                           malformed=lambda fault: StoredResults("malformed", detail=fault.detail))
        return stored or StoredResults("absent-order", detail=f"order not found: {order}")

    def feature(self, parent: str, *, store: FilePath) -> Feature:
        return self._ask(["feature", parent, "--store", str(store), "--json"], Feature.from_answer)

    def add_dependency(self, child: str, producer: str, *, store: FilePath, at: str, actor: str,
                       evidence: Sequence[str] = ()) -> dict:
        return self._change(["add-dependency", child, "--depends-on", producer], store, at, actor, evidence)

    def close(self, child: str, *, store: FilePath, at: str, actor: str, disposition: CloseDisposition,
              evidence: Sequence[str] = ()) -> dict:
        if refusal := close_refusal(evidence, self.stored_results(child, store=store)):
            raise PolicyFault(refusal)
        match disposition.kind:
            case "removed":
                words = ["--removed"]
            case "kept":
                words = _repeated("--kept", disposition.kept)
            case "clean-failed":
                words = ["--clean-failed", disposition.error]
        return self._change(["close", child, *words], store, at, actor, evidence)

    def cleanup_pending(self, *, store: FilePath) -> tuple[PendingCleanup, ...]:
        return self._ask(["cleanup-pending", "--store", str(store), "--json"], PendingCleanup.from_answer)

    def cleanup_resolved(self, child: str, *, store: FilePath, at: str, actor: str,
                         evidence: Sequence[str] = ()) -> dict:
        return self._change(["cleanup-resolved", child], store, at, actor, evidence)

    def _change(self, words: Sequence[str], store: FilePath, at: str, actor: str,
                evidence: Sequence[str]) -> dict:
        return self._ask([*words, "--store", str(store), "--at", at, "--actor", actor,
                          *_repeated("--evidence", evidence), "--json"], _record)

    def _ask_promotion(self, words: Sequence[str], store: FilePath | None, parse: Callable[[dict], _T]) -> _T:
        place = [] if store is None else ["--store", str(store)]
        return self._ask([*words, *place, "--json"], parse, exit_only=(4, 5))

    def _ask(self, words: Sequence[str], parse: Callable[[dict], _T], exit_only: tuple[int, ...] = (),
             absent: tuple[int, str] | None = None,
             malformed: Callable[[PolicyFault], _T] | None = None) -> _T | None:
        try:
            result = self.proc.run([self.binary, *words], capture="both", stdin=b"")
        except ProcessError as error:
            raise PolicyFault("missing-binary", str(error).strip()) from error
        try:
            return parse(_answer(result, exit_only))
        except PolicyFault as error:
            if (result.returncode, error.outcome) == absent:
                return None
            error.detail = "\n".join(text for text in (result.text().strip(), result.error_text().strip()) if text)
            if malformed is not None and result.returncode == 0 and error.outcome in ("unreadable-json", "ok-false"):
                return malformed(error)
            raise
