"""The ccjin process boundary."""
import json

from dan.jin.argv import prove_words
from dan.jin.proof import read_proof
from dan.model.errors import JinError, ProcessError
from dan.model.jin import Proof
from dan.ports.proc import Proc


class Ccjin:
    def __init__(self, proc: Proc, binary: str):
        self.proc, self.binary = proc, binary

    def _run(self, root, words, env):
        try:
            return self.proc.run(words, cwd=str(root), env=env, capture="both", stdin=b"")
        except ProcessError as error:
            raise JinError(f"{self.binary} could not start: {error}") from error

    @staticmethod
    def _decode(result):
        try:
            answer = json.loads(result.text())
        except ValueError:
            answer = None
        return answer if isinstance(answer, dict) else None

    def prove(self, root, *, level, base=None, within=None, env=None) -> Proof:
        words = prove_words(self.binary, level, base=base, within=within)
        while True:
            result = self._run(root, words, env)
            if result.returncode != 5:
                break
        answer = self._decode(result)
        if answer is None or answer.get("exit") != result.returncode:
            detail = (result.error_text() or result.text()).strip()[:500]
            raise JinError(f"ccjin prove exited {result.returncode}: invalid answer {detail}")
        return read_proof(answer)

    def start_prove(self, root, *, level, env, log, nice, base=None, within=None):
        words = prove_words(self.binary, level, base=base, within=within)
        return self.proc.start_job(words, cwd=str(root), env=env,
                                   new_session=True, stream=False, log=log, nice=nice)

    def tests_for(self, root, files, *, env=None):
        if not files:
            return []
        result = self._run(root, [self.binary, "tests-for", *files, "--json"], env)
        if result.returncode:
            raise JinError(f"ccjin tests-for exited {result.returncode}: {result.error_text().strip()}")
        answer = self._decode(result) or {}
        rows = answer.get("tests")
        keys = ("test", "file", "result_id", "outcome")
        if (type(answer.get("version")) is not int or answer["version"] != 1 or not isinstance(rows, list)
                or any(not isinstance(row, dict) or not all(isinstance(row.get(k), str) for k in keys)
                       for row in rows)):
            raise JinError("ccjin tests-for returned invalid registrations")
        return [{key: row[key] for key in keys} for row in rows]
