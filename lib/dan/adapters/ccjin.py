"""The ccjin process boundary."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from dan.adapters.ting_sync import TingSync
from dan.jin.argv import prove_words
from dan.jin.proof import read_proof
from dan.model.errors import JinError, ProcessError
from dan.model.jin import Proof
from dan.model.jin_levels import jin_levels
from dan.model.jin_queue_unavailable import JinQueueUnavailable
from dan.model.process import Result
from dan.ports.proc import Proc


def _detail(result: Result) -> str:
    return (result.stderr or result.stdout)[:4096].decode(errors="replace").strip()[:500]


def _failure(result: Result, message: str) -> JinError:
    if any(b"build queue unavailable" in stream for stream in (result.stderr, result.stdout)):
        return JinQueueUnavailable(message)
    return JinError(message)


class Ccjin:
    def __init__(self, proc: Proc, binary: str, *, answer_cap: int = 256 * 1024 * 1024,
                 sync: TingSync | None = None, slot: bool = False):
        self.proc, self.binary = proc, binary
        self.answer_cap = answer_cap
        self.batch, self.slot = sync, slot

    def _synced_env(self, root, env, *, slot: bool):
        """Wait for Ting, then give the environment for this one launch. Without a batch, every launch syncs."""
        batch = self.batch or TingSync(self.proc, operation_id=str(uuid4()))
        return batch.launch(root, env, slot=slot)

    def declared_levels(self, root: Path, *, env: dict[str, str] | None = None) -> list[str] | None:
        try:
            text = (root / "jin.toml").read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None
        return jin_levels(text)

    def _run(self, root, words, env, *, slot: bool) -> Result:
        env = self._synced_env(root, env, slot=slot)
        try:
            with TemporaryDirectory() as folder:
                path = Path(folder) / "answer"
                stderr_path = Path(folder) / "stderr"
                result = self.proc.run(words, cwd=str(root), env=env, capture="both", stdin=b"",
                                       stdout_log=str(path), stderr_log=str(stderr_path))
                size = os.stat(path).st_size
                if size > self.answer_cap:
                    raise JinError(f"ccjin {words[1]} answer is {size} bytes, over the {self.answer_cap}-byte cap")
                try:
                    stderr = stderr_path.read_bytes()
                except FileNotFoundError:
                    stderr = b""
                with path.open("rb") as answer:
                    return Result(result.returncode, answer.read(size), stderr)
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
        result = self._run(root, words, env, slot=self.slot)
        answer = self._decode(result)
        if answer is None or answer.get("exit") != result.returncode:
            raise _failure(result, f"ccjin prove exited {result.returncode}: invalid answer {_detail(result)}")
        try:
            return read_proof(answer)
        except JinError as error:
            raise _failure(result, str(error)) from error

    def proven(self, root: Path, *, level: str, zone: str | None = None,
               env: dict[str, str] | None = None) -> dict:
        words = [self.binary, "proven", "--level", level]
        if zone:
            words.extend(["--zone", zone])
        words.append("--json")
        result = self._run(root, words, env, slot=False)
        answer = self._decode(result)
        if (result.returncode in (0, 1) and answer is not None and answer.get("exit") == result.returncode
                and isinstance(answer.get("findings"), list)):
            return answer
        raise _failure(result, f"ccjin proven exited {result.returncode}: invalid answer {_detail(result)}")

    def start_prove(self, root, *, level, env, log, nice, base=None, within=None):
        words = prove_words(self.binary, level, base=base, within=within)
        return self.proc.start_job(words, cwd=str(root), env=self._synced_env(root, env, slot=self.slot),
                                   new_session=True, stream=False, log=log, nice=nice)

    def tests_for(self, root, files, *, env=None):
        if not files:
            return []
        result = self._run(root, [self.binary, "tests-for", *files, "--json"], env, slot=self.slot)
        if result.returncode:
            raise _failure(result, f"ccjin tests-for exited {result.returncode}: {_detail(result)}")
        answer = self._decode(result) or {}
        rows = answer.get("tests")
        keys = ("test", "file", "result_id", "outcome")
        if (type(answer.get("version")) is not int or answer["version"] != 1 or not isinstance(rows, list)
                or any(not isinstance(row, dict) or not all(isinstance(row.get(k), str) for k in keys)
                       for row in rows)):
            raise _failure(result, "ccjin tests-for returned invalid registrations")
        return [{key: row[key] for key in keys} for row in rows]
