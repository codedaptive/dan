"""In-memory level selection and results keyed by test inputs."""
import json
from collections.abc import Callable
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath

from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.jin.argv import prove_words
from dan.model.errors import JinError
from dan.model.jin import Proof, TestResult
from dan.model.jin_levels import jin_levels
from dan.model.jin_queue_unavailable import JinQueueUnavailable
from dan.model.process import Result


@dataclass(frozen=True)
class Check:
    covers: tuple[str, ...]
    passes: Callable[[dict], bool]
    level: str = "zut"

    def covers_path(self, path):
        return not self.covers or any(
            path == c or path.startswith(c + "/") or fnmatchcase(path, c) for c in self.covers
        )


class FakeJin:
    """Jin 2 inventory, with per-test registrations keyed by the covered input snapshot."""

    def __init__(self, clock: FakeClock, tests: dict[str, Check], *, recorded=True, indexed=True,
                 proc=None, queue_available: bool = True):
        self.queue_available = queue_available
        self.jin_toml: dict[str, str] = {}
        self.clock, self.tests = clock, dict(tests)
        self.proc = proc or FakeProc(clock)
        self.recorded, self.indexed = recorded, indexed
        self.calls = []
        self.pending = 0
        self.has_store = recorded
        self.files = {}
        self.results = {}
        self.disputed = set()
        self.proven_answer = {
            "answered": 0, "check_deadline": None, "exit": 1, "fault": None, "feedback": [],
            "findings": ["not proven: no receipt"], "inventory": 0, "left_out": [], "not_run": [],
            "planned": [], "ran": 0, "receipts": [], "refusal": None, "remaining": 0,
            "size": None, "skipped": [], "tests": [], "wide": None,
        }

    def declared_levels(self, root: Path, *, env: dict[str, str] | None = None) -> list[str] | None:
        self.calls.append(("declared_levels", root, env))
        text = self.jin_toml.get(str(root))
        return jin_levels(text) if text is not None else None

    def _require_queue(self, verb: str) -> None:
        if not self.queue_available:
            raise JinQueueUnavailable(f"ccjin {verb} exited 1: build queue unavailable")

    def proven(self, root: Path, *, level: str, zone: str | None = None,
               env: dict[str, str] | None = None) -> dict:
        self._require_queue("proven")
        self.calls.append(("proven", root, level, zone, env))
        return self.proven_answer.copy()

    def start_prove(self, root, *, level, env, log, nice, base=None, within=None):
        def run(call):
            if self.pending:
                self.pending -= 1
                self.calls.append(("prove", root, level, base, within, call.env))
                return 0, Result(5, b'{"exit":5}\n')
            proof = self.prove(root, level=level, base=base, within=within, env=call.env)
            return 0, Result(proof["exit"], (json.dumps(proof) + "\n").encode())

        self.proc.programs["ccjin"] = run
        return self.proc.start_job(prove_words("ccjin", level, base=base, within=within), cwd=str(root), env=env,
                                   new_session=True, stream=False, log=log, nice=nice)

    def tests_for(self, root, files, *, env=None):
        self._require_queue("tests-for")
        if not files:
            return []
        self.calls.append(("tests-for", root, files, env))
        if not self.has_store:
            raise JinError("no inventory")
        rows = []
        for path in dict.fromkeys(str(PurePosixPath(p)) for p in files):
            if path not in self.files:
                continue
            seen = set()
            for (name, inputs), (result_id, outcome, _) in reversed(self.results.items()):
                if name not in seen and (path, self.files[path]) in inputs:
                    rows.append(dict(file=path, test=name, result_id=result_id, outcome=outcome))
                    seen.add(name)
        return rows

    def prove(self, root, *, level, base=None, within=None, env=None) -> Proof:
        self._require_queue("prove")
        self.calls.append(("prove", root, level, base, within, env))
        self.has_store = True
        if not self.recorded:
            return self._refusal(3, "Declare tests with # codechi:test <level>")
        levels = ("zut", "zit", "rit")
        if level not in levels:
            return self._refusal(4, "unknown level")
        if not self.indexed:
            return {**self._refusal(4, "Ting not ready, nothing run: Ting has no index of this folder"),
                    "fault": {"reason": "ting-not-ready", "slower_path": "the same command once ready"}}
        return self._proof(self.files, levels[:levels.index(level) + 1])

    def _refusal(self, code, reason):
        return Proof(
            exit=code, inventory=0, answered=0, ran=0, remaining=0, tests=[], refusal=reason, findings=[], feedback=[]
        )

    def _proof(self, files, levels):
        rows = []
        answered = ran = remaining = 0
        for name, test in self.tests.items():
            if test.level not in levels:
                continue
            inputs = {p: value for p, value in files.items() if test.covers_path(p)}
            key = name, tuple(sorted(inputs.items()))
            cached = key in self.results
            if cached:
                answered += 1
            else:
                before = self.clock.monotonic()
                outcome = "pass" if test.passes(inputs) else "fail"
                self.results[key] = (f"{len(self.results) + 1:016x}", outcome, self.clock.monotonic() - before)
                ran += 1
            result_id, outcome, seconds = self.results[key]
            rows.append(
                TestResult(
                    test=name,
                    result_id=result_id,
                    outcome=outcome,
                    seconds=0.0 if cached else seconds,
                    answered=cached,
                    disputed=result_id in self.disputed,
                )
            )
        failed = any(row["disputed"] or row["outcome"] != "pass" for row in rows)
        code = int(failed)
        return Proof(
            exit=code, inventory=len(rows), answered=answered, ran=ran, remaining=remaining,
            tests=rows, refusal=None, findings=[], feedback=[],
        )
