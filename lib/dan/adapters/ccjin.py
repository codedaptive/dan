"""Jin 2 sends the proof directly. Legacy ccjin proves whole checks and identifies results by receipt."""

import json
import re

from dan.jin.argv import json_words, prove_words
from dan.jin.proof import read_proof
from dan.jin.receipts import ReceiptSelection, receipt_proof
from dan.model.errors import JinError, ProcessError
from dan.model.jin import Proof
from dan.ports.proc import Proc


class _Cli:
    def __init__(self, proc: Proc, binary: str):
        self.proc = proc
        self.binary = binary

    def _run(self, root, words, env):
        try:
            return self.proc.run([self.binary, *words], cwd=str(root), env=env, capture="both", stdin=b"")
        except ProcessError as error:
            raise JinError(f"{self.binary} could not start: {error}") from error

    @staticmethod
    def _decode(result):
        try:
            answer = json.loads(result.text())
        except ValueError:
            answer = None
        return answer if isinstance(answer, dict) else None

    def _json(self, root, words, env):
        result = self._run(root, json_words(words), env)
        answer = self._decode(result)
        if answer is None or type(answer.get("exit")) is not int or answer["exit"] != result.returncode:
            raise JinError(
                f"{self.binary} {words[0]} exited {result.returncode}: invalid answer "
                f"{(result.text() or result.error_text()).strip()[:300]}"
            )
        return answer


class Cjin(_Cli):
    def start_prove(self, root, *, env, log, nice):
        return self.proc.start_job(prove_words(self.binary), cwd=str(root), env=env,
                                   new_session=True, stream=False, log=log, nice=nice)

    def tests_for(self, root, files, *, env=None):
        if not files:
            return []
        result = self._run(root, json_words(["tests-for", *files]), env)
        if result.returncode:
            raise JinError(f"cjin tests-for exited {result.returncode}: {result.error_text().strip()}")
        answer = self._decode(result) or {}
        rows = answer.get("tests")
        keys = ("test", "file", "result_id", "outcome")
        if (type(answer.get("version")) is not int or answer["version"] != 1 or not isinstance(rows, list)
                or any(not isinstance(row, dict) or not all(isinstance(row.get(k), str) for k in keys)
                       for row in rows)):
            raise JinError("cjin tests-for returned invalid registrations")
        return [{key: row[key] for key in keys} for row in rows]

    def prove(self, root, *, base=None, env=None) -> Proof:
        words = ["prove", *(("--base", base) if base is not None else ())]
        return read_proof("prove", self._json(root, words, env))

    def proven(self, root, commit=None, *, env=None) -> Proof:
        words = ["proven", *([commit] if commit is not None else [])]
        return read_proof("proven", self._json(root, words, env))


class Ccjin(_Cli, ReceiptSelection):
    def start_checks(self, root, selectors, *, env):
        return self.proc.start_job([self.binary, "run", *selectors], cwd=str(root), env=env, new_session=True)

    def capture(self, root, words, *, env=None, capture="both", stdin=None, log=None):
        return self.proc.run([self.binary, *words], cwd=str(root), env=env, capture=capture, stdin=stdin, log=log)

    def answer(self, root, words, *, env, tail=False):
        result = self.capture(root, json_words(words), env=env, capture="both" if tail else "stdout", stdin=None)
        answer = self._decode(result)
        return answer, result.text() if answer is None else "", result.error_text()

    def display(self, root, words, *, env):
        return self.execute(root, [self.binary, *words], env=env)

    def execute(self, root, command, *, env):
        return self.proc.run(command, cwd=str(root), env=env, capture="inherit", stdin=None).returncode

    def version(self, root, *, env=None):
        result = self._run(root, ["--version"], env)
        found = re.match(r"ccjin (\d+)\.(\d+)\.(\d+)", result.text())
        return tuple(map(int, found.groups())) if found else (0,)

    def checks(self, root, *, env=None):
        return self._checks(root, ["checks"], env)

    def commit_receipts(self, root, commit, *, env=None):
        return self._checks(root, ["proven", commit], env)

    def receipt(self, root, result_id, *, env=None):
        return self._json(root, ["show", result_id], env)

    def status(self, root, selectors=(), *, level=None, env=None):
        return self._checks(root, ["status", *(("--level", level) if level else ()), *selectors], env)

    def run_checks(self, root, selectors=(), *, level=None, fresh=False, failed=False, command=(), env=None):
        words = ["run", *(("--level", level) if level else ()), *selectors]
        if fresh:
            words.append("--fresh")
        if failed:
            words.append("--failed")
        if command:
            words.extend(("--", *command))
        return self._checks(root, words, env)

    def _checks(self, root, words, env):
        answer = self._json(root, words, env)
        if not answer.get("error") and (
            not isinstance(answer.get("checks"), list)
            or any(
                not isinstance(row, dict) or not isinstance(row.get("id"), str) or "verdict" not in row
                for row in answer["checks"]
            )
        ):
            raise JinError(f"ccjin {words[0]} returned an invalid check list")
        return answer

    def proven(self, root, commit=None, *, env=None) -> Proof:
        answer = self.status(root, env=env) if commit is None else self.commit_receipts(root, commit, env=env)
        return receipt_proof(answer, running=False)
