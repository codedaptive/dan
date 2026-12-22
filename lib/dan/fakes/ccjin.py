"""In-memory level selection and results keyed by test inputs."""
import json
from collections.abc import Callable
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.jin.argv import prove_words
from dan.model.errors import JinError
from dan.model.jin import Proof, TestResult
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

    def __init__(self, clock: FakeClock, tests: dict[str, Check], *, recorded=True, proc=None):
        self.clock, self.tests = clock, dict(tests)
        self.proc = proc or FakeProc(clock)
        self.recorded = recorded
        self.calls = []
        self.pending = 0
        self.has_store = recorded
        self.files = {}
        self.results = {}
        self.disputed = set()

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
        self.calls.append(("prove", root, level, base, within, env))
        self.has_store = True
        levels = ("zut", "zit", "rit")
        if level not in levels:
            listed = ", ".join(levels)
            slower = f"a listed level ({listed}), or the word added to levels in jin.toml"
            refused = self._refusal(4, f"{level} is not one of the levels in jin.toml (levels: {listed}).\n"
                                       f"tool fault: unknown-level; slower path: {slower}")
            refused["fault"] = {"reason": "unknown-level", "slower_path": slower}
            return refused
        proof = self._proof(self.files, levels[:levels.index(level) + 1] if self.recorded else levels)
        if self.pending:
            proof["exit"] = 5
            proof["remaining"] = self.pending
            self.pending -= 1
        return proof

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
            exit=code,
            inventory=len(rows),
            answered=answered,
            ran=ran,
            remaining=remaining,
            tests=rows,
            refusal=None,
            findings=[],
            feedback=[],
        )
