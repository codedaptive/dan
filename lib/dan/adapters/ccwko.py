import json
from collections.abc import Mapping, Sequence
from pathlib import Path

from dan.model.errors import ProcessError
from dan.model.policy_fault import PolicyFault
from dan.model.process import Result
from dan.model.promotion import Evaluation
from dan.ports.files import Files
from dan.ports.proc import Proc


def _evaluation(result: Result) -> Evaluation:
    try:
        answer = json.loads(result.stdout)
    except ValueError:
        answer = None
    if not isinstance(answer, dict):
        raise PolicyFault(f"exit {result.returncode}" if result.returncode else "unreadable-json")
    if result.returncode or answer.get("ok") is not True:
        rule = answer.get("rule")
        if isinstance(rule, str) and rule.strip():
            raise PolicyFault(rule)
        raise PolicyFault(f"exit {result.returncode}" if result.returncode else "ok-false")
    return Evaluation.from_answer(answer)


class Ccwko:
    def __init__(self, proc: Proc, files: Files, binary: str) -> None:
        self.proc, self.files, self.binary = proc, files, binary

    def evaluate(self, transition: str, parent: str, revision: str, scope: str,
                 policy: Mapping, results: Sequence[Mapping], *,
                 revisions: Mapping[str, str] | None = None) -> Evaluation:
        folder = self.files.temporary_folder(prefix="ccwko-")
        try:
            policy_path = Path(folder) / "policy.json"
            results_path = Path(folder) / "results.json"
            self.files.write_text(policy_path, json.dumps(policy))
            self.files.write_text(results_path, json.dumps(list(results)))
            words = [self.binary, "evaluate", "--transition", transition, "--parent", parent,
                     "--revision", revision]
            for name, rev in (revisions or {}).items():
                words.extend(["--revision-of", f"{name}={rev}"])
            words.extend(["--scope", scope, "--policy", str(policy_path), "--results", str(results_path), "--json"])
            result = self.proc.run(words, capture="both", stdin=b"")
        except ProcessError as error:
            raise PolicyFault("missing-binary", str(error).strip()) from error
        finally:
            self.files.discard_folder(folder)
        try:
            return _evaluation(result)
        except PolicyFault as error:
            error.detail = "\n".join(text for text in (result.text().strip(), result.error_text().strip()) if text)
            raise
