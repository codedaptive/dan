"""In-memory checks, covered inputs, immutable results and per-commit proof snapshots."""
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from fnmatch import fnmatchcase

from dan.fakes.clock import FakeClock
from dan.jin.receipts import receipt_proof, selection_required
from dan.model.errors import JinError
from dan.model.jin import Proof, TestResult


@dataclass(frozen=True)
class Check:
    covers: tuple[str, ...]
    passes: Callable[[dict], bool]
    level: str = "unit"
    kind: str = "command"

    def covers_path(self, path):
        return not self.covers or any(path == c or path.startswith(c + "/") or fnmatchcase(path, c)
                                      for c in self.covers)


class FakeReceiptJin:
    """One store per project. Predicates evaluate actual inputs, including ad hoc command checks."""
    def __init__(self, clock: FakeClock, checks=None, *, commands=None, version=(1, 0, 0)):
        self.clock = clock
        self.declared = dict(checks or {})
        self.commands = dict(commands or {})
        self.release = version
        self.files = {}
        self.results = {}
        self.latest = {}
        self.commits = {}

    def version(self, root, *, env=None):
        return self.release

    def commit(self, root):
        name = f"{len(self.commits) + 1:040x}"
        self.commits[name] = self.status(root)
        self.commits["HEAD"] = self.commits[name]
        return name

    def _row(self, name, check, run=False, fresh=False):
        inputs = {p: value for p, value in self.files.items() if check.covers_path(p)}
        previous = self.latest.get(name)
        current = previous and self.results[previous]["inputs"] == inputs
        executed = run and (fresh or not current)
        start = self.clock.monotonic()
        if executed:
            verdict = "proven" if check.passes(inputs.copy()) else "failed"
            result_id = f"{len(self.results) + 1:016x}"
            self.results[result_id] = {"receipt": result_id, "inputs": inputs, "verdict": verdict, "exit": 0, "tools": {},
                                           "check": {"id": name, "level": check.level, "kind": check.kind}}
            self.latest[name] = result_id
        result_id = self.latest.get(name)
        verdict = self.results[result_id]["verdict"] if result_id else None
        return {"id": name, "level": check.level, "kind": check.kind, "covers": list(check.covers), "receipt": result_id,
                    "verdict": verdict if executed or current else "unproven", "receipt_verdict": verdict,
                    "answered": bool(run and not executed), "ran_seconds": self.clock.monotonic() - start if executed else None,
                    "in_store_only": False, "failures": [], "disputed": [], "flaky": []}

    def _select(self, verb, selectors, level, *, fresh=False, failed=False, command=()):
        checks = self.declared
        if command:
            if tuple(command) not in self.commands:
                raise JinError(f"unknown command check {command}")
            checks = {repr(command): self.commands[tuple(command)]}
        rows = []
        for name, check in checks.items():
            if level and level != check.level:
                continue
            if selectors and name not in selectors and not any(check.covers_path(s) for s in selectors):
                continue
            if failed and (check.kind == "command" or name not in self.latest
                           or self.results[self.latest[name]]["verdict"] != "failed"):
                row = self._row(name, check)
                rows.append(row | {"verdict": "unproven", "receipt": None})
                continue
            rows.append(self._row(name, check, verb == "run", fresh or failed))
        code = 0
        if verb != "checks":
            if not rows:
                code = 2
            elif any(r["verdict"] == "failed" for r in rows):
                code = 1
            elif failed or any(r["verdict"] == "unproven" for r in rows):
                code = 6
        return {"verb": verb, "exit": code, "checks": rows, "problems": []}

    def checks(self, root, *, env=None):
        return self._select("checks", (), None)

    def commit_receipts(self, root, commit, *, env=None):
        if commit not in self.commits:
            return {"exit": 2, "error": f"unknown commit {commit}"}
        return deepcopy(self.commits[commit]) | {"verb": "proven", "commit": commit}

    def receipt(self, root, result_id, *, env=None):
        if result_id not in self.results:
            return {"exit": 2, "error": f"unknown receipt {result_id}"}
        return deepcopy(self.results[result_id])

    def status(self, root, selectors=(), *, level=None, env=None):
        return self._select("status", selectors, level)

    def run_checks(self, root, selectors=(), *, level=None, fresh=False, failed=False, command=(), env=None):
        return self._select("run", selectors, level, fresh=fresh, failed=failed, command=command)

    def prove(self, root, *, base=None, env=None):
        return selection_required(base)

    def proven(self, root, commit=None, *, env=None):
        if commit is None:
            answer = self.status(root, env=env)
        else:
            answer = self.commit_receipts(root, commit)
        return receipt_proof(answer, running=False)


class FakeJin:
    """Jin 2 inventory, with per-test registrations keyed by the covered input snapshot."""

    def __init__(self, clock: FakeClock, tests: dict[str, Check], *, recorded=True, batch_size=60):
        self.clock, self.tests = clock, dict(tests)
        self.recorded, self.batch_size = recorded, batch_size
        self.has_store = recorded
        self.files = {}
        self.commits = {}
        self.results = {}
        self.disputed = set()

    def commit(self, root):
        name = f"{len(self.commits) + 1:040x}"
        self.commits[name] = self.commits["HEAD"] = self.files.copy()
        return name

    def prove(self, root, *, base=None, env=None) -> Proof:
        # A first refusal creates the store, but only explicit recording admits the project.
        self.has_store = True
        if not self.recorded:
            return self._refusal(3, "Run prove --record for the unrecorded tests")
        # The CLI accepts an unresolved base. Reuse still requires identical test inputs.
        return self._proof(self.files, run=True)

    def proven(self, root, commit=None, *, env=None) -> Proof:
        if not self.has_store:
            return self._refusal(4, "no inventory")
        if not self.recorded:
            return Proof(exit=1, inventory=0, answered=0, ran=0, remaining=0, tests=[], refusal=None,
                         findings=["not proven: no recorded tests"], feedback=[])
        if commit is not None and commit not in self.commits:
            return self._refusal(4, f"unknown commit {commit}")
        return self._proof(self.files if commit is None else self.commits[commit], run=False)

    def _refusal(self, code, reason):
        return Proof(exit=code, inventory=0, answered=0, ran=0, remaining=0,
                     tests=[], refusal=reason, findings=[], feedback=[])

    def _proof(self, files, *, run):
        rows = []
        answered = ran = remaining = 0
        started = self.clock.monotonic()
        for name, test in self.tests.items():
            inputs = {p: value for p, value in files.items() if test.covers_path(p)}
            key = name, tuple(sorted(inputs.items()))
            cached = key in self.results
            if cached:
                answered += 1
            elif run and ran < self.batch_size and self.clock.monotonic() - started < 360:
                before = self.clock.monotonic()
                outcome = "pass" if test.passes(inputs) else "fail"
                self.results[key] = (f"{len(self.results) + 1:016x}", outcome, self.clock.monotonic() - before)
                ran += 1
            else:
                remaining += 1
                continue
            result_id, outcome, seconds = self.results[key]
            rows.append(TestResult(test=name, result_id=result_id, outcome=outcome, seconds=0.0 if cached else seconds,
                                   answered=cached, disputed=result_id in self.disputed))
        failed = any(row["disputed"] or row["outcome"] != "pass" for row in rows)
        code = 5 if run and remaining else int(failed or remaining > 0)
        return Proof(exit=code, inventory=len(self.tests), answered=answered, ran=ran, remaining=remaining,
                     tests=rows, refusal=None, findings=[], feedback=[])
