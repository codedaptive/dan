import json
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import TypeVar

from dan.model.errors import ProcessError
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.model.process import Result
from dan.model.promotion import Evaluation
from dan.ports.files import Files
from dan.ports.proc import Proc

_T = TypeVar("_T")


def _answer(result: Result) -> dict:
    try:
        answer = json.loads(result.stdout)
    except ValueError:
        answer = None
    if result.returncode in (4, 5) or result.returncode and not isinstance(answer, dict):
        raise PolicyFault(f"exit {result.returncode}")
    if not isinstance(answer, dict):
        raise PolicyFault("unreadable-json")
    if result.returncode or answer.get("ok") is not True:
        rule = answer.get("rule")
        if isinstance(rule, str) and rule.strip():
            raise PolicyFault(rule)
        raise PolicyFault(f"exit {result.returncode}" if result.returncode else "ok-false")
    return answer


class Ccwko:
    def __init__(self, proc: Proc, files: Files, binary: str) -> None:
        self.proc, self.files, self.binary = proc, files, binary

    def evaluate(self, transition: str, parent: str, revision: str, scope: str,
                 policy: Mapping, results: Sequence[Mapping], *,
                 revisions: Mapping[str, str] | None = None, order: str | None = None,
                 store: str | None = None) -> Evaluation:
        folder = self.files.temporary_folder(prefix="ccwko-")
        try:
            policy_path = Path(folder) / "policy.json"
            results_path = Path(folder) / "results.json"
            self.files.write_text(policy_path, json.dumps(policy))
            self.files.write_text(results_path, json.dumps(list(results)))
            words = ["evaluate", "--transition", transition, "--parent", parent, "--revision", revision]
            for name, rev in (revisions or {}).items():
                words.extend(["--revision-of", f"{name}={rev}"])
            words.extend(["--scope", scope, "--policy", str(policy_path), "--results", str(results_path)])
            if order is not None:
                words.extend(["--order", order])
            return self._ask(words, store, Evaluation.from_answer)
        finally:
            self.files.discard_folder(folder)

    def record_result(self, order: str, result: PolicyResult, *, store: str | None = None) -> None:
        words = ["result", order, "--result-id", result.id, "--name", result.name, "--outcome", result.outcome,
                 "--revision", result.revision, "--scope", result.scope, "--at", result.at, "--actor", result.actor]
        for reference in result.evidence:
            words.extend(["--evidence", reference])
        if result.supersedes is not None:
            words.extend(["--supersedes", result.supersedes])
        self._ask(words, store, lambda answer: None)

    def _ask(self, words: list[str], store: str | None, read: Callable[[dict], _T]) -> _T:
        place = [] if store is None else ["--store", store]
        try:
            result = self.proc.run([self.binary, *words, *place, "--json"], capture="both", stdin=b"")
        except ProcessError as error:
            raise PolicyFault("missing-binary", str(error).strip()) from error
        try:
            return read(_answer(result))
        except PolicyFault as error:
            error.detail = "\n".join(text for text in (result.text().strip(), result.error_text().strip()) if text)
            raise
