"""In-memory checks, covered inputs, immutable results and per-commit proof snapshots."""

import json
from collections.abc import Callable
from copy import deepcopy
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import PurePosixPath
from shlex import join

from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.jin.argv import json_words, prove_words
from dan.jin.receipts import ReceiptSelection, receipt_proof
from dan.model.errors import JinError
from dan.model.jin import Proof, TestResult
from dan.model.process import Result


@dataclass(frozen=True)
class Check:
    covers: tuple[str, ...]
    passes: Callable[[dict], bool]
    level: str = "unit"
    kind: str = "command"
    runner: str = ""
    flaky_ok: bool = False

    def covers_path(self, path):
        return not self.covers or any(
            path == c or path.startswith(c + "/") or fnmatchcase(path, c) for c in self.covers
        )


class FakeReceiptJin(ReceiptSelection):
    """One store per project. Predicates evaluate actual inputs, including ad hoc command checks."""

    def __init__(self, clock: FakeClock, checks=None, *, commands=None, version=(1, 0, 0), files=None, proc=None):
        self.proc = proc or FakeProc(clock, files=files)
        self.output_files = files
        self.invocations = []
        self.capture_error: Result | None = None
        self.clock = clock
        self.declared = dict(checks or {})
        self.commands = dict(commands or {})
        self.release = version
        self.calls = []
        self.count_cached_runs = False
        self.files = {}
        self.results = {}
        self.latest = {}
        self.commits = {}

    def start_checks(self, root, selectors, *, env):
        def execute(request):
            return 0, self.capture(request.cwd, list(request.argv[1:]), env=request.env, capture="merged")

        self.proc.programs["ccjin"] = execute
        return self.proc.start_job(["ccjin", "run", *selectors], cwd=str(root), env=env, new_session=True)

    def capture(self, root, words, *, env=None, capture="both", stdin=None, log=None):
        self.calls.append(list(words))
        self.invocations.append((root, list(words), env, log))
        if self.capture_error is not None:
            return self.capture_error
        args = list(words)
        if "--json" in args:
            args.remove("--json")
        answer = self._answer(root, args, env)
        if "--json" in words:
            output = (json.dumps(answer) + "\n").encode()
        else:
            output = "".join(f"{row['id']} {row['verdict']}\n" for row in answer.get("checks", [])).encode()
        if log is not None and self.output_files is not None:
            self.output_files.append(log, output)
        if log is not None or capture in ("inherit", "discard", "stderr"):
            output = b""
        return Result(answer["exit"], output)

    def answer(self, root, words, *, env, tail=False):
        self.calls.append(json_words(words))
        return self._answer(root, words, env), "", ""

    def _answer(self, root, words, env):
        verb, *args = words
        if verb == "checks":
            answer = self.checks(root, env=env)
        elif verb == "proven":
            answer = self.commit_receipts(root, *args, env=env)
        elif verb == "show":
            answer = self.receipt(root, *args, env=env)
        else:
            command = ()
            if "--" in args:
                i = args.index("--")
                command, args = tuple(args[i + 1 :]), args[:i]
            level = None
            if "--level" in args:
                i = args.index("--level")
                level = args.pop(i + 1)
                args.pop(i)
            if verb == "status":
                answer = self.status(root, tuple(args), level=level, env=env)
            elif verb == "run":
                fresh, failed = "--fresh" in args, "--failed" in args
                selectors = tuple(arg for arg in args if arg not in ("--fresh", "--failed"))
                answer = self.run_checks(
                    root, selectors, level=level, fresh=fresh, failed=failed, command=command, env=env
                )
            else:
                raise JinError(f"unknown receipt verb {verb}")
        return answer

    def display(self, root, words, *, env):
        self.calls.append(list(words))
        answer = self._answer(root, words, env)
        return answer["exit"]

    def execute(self, root, command, *, env):
        args = list(command)
        if args and args[0] == "env":
            args.pop(0)
        while args and "=" in args[0]:
            args.pop(0)
        return self.display(root, args[1:], env=env)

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
            self.results[result_id] = {
                "receipt": result_id,
                "inputs": inputs,
                "verdict": verdict,
                "exit": 0,
                "tools": {check.runner: {}} if check.runner else {},
                "check": {"id": name, "level": check.level, "kind": check.kind},
            }
            self.latest[name] = result_id
        result_id = self.latest.get(name)
        verdict = self.results[result_id]["verdict"] if result_id else None
        return {
            "id": name,
            "level": check.level,
            "kind": check.kind,
            "covers": list(check.covers),
            "receipt": result_id,
            "verdict": verdict if executed or current else "unproven",
            "receipt_verdict": verdict,
            "answered": bool(run and not executed),
            "ran_seconds": self.clock.monotonic() - start if executed else None,
            "in_store_only": False,
            "failures": deepcopy(self.results[result_id].get("failures", []))
            if result_id and (current or executed)
            else [],
            "disputed": [],
            "flaky": [],
        }

    def _select(self, verb, selectors, level, *, fresh=False, failed=False, command=()):
        checks = self.declared
        if command:
            if tuple(command) not in self.commands:
                raise JinError(f"unknown command check {command}")
            checks = {join(command): self.commands[tuple(command)]}
        rows = []
        for name, check in checks.items():
            if level and level != check.level:
                continue
            if selectors and name not in selectors and not any(check.covers_path(s) for s in selectors):
                continue
            if failed and (
                check.kind == "command"
                or name not in self.latest
                or self.results[self.latest[name]]["verdict"] != "failed"
            ):
                row = self._row(name, check)
                rows.append(row | {"verdict": "unproven", "receipt": None})
                continue
            rows.append(self._row(name, check, verb == "run", fresh or failed))
        code = 0
        if verb != "checks":
            if not rows:
                code = 2
            elif any(r["verdict"] in ("failed", "broken") for r in rows):
                code = 1
            elif any(r["verdict"] == "flaky" and not checks[r["id"]].flaky_ok for r in rows):
                code = 7
            elif failed or any(r["verdict"] == "unproven" for r in rows):
                code = 6
        result = {"verb": verb, "exit": code, "checks": rows, "problems": []}
        if verb == "run" and (self.count_cached_runs or any(r["ran_seconds"] is not None for r in rows)):
            result["saved"] = {
                "runs_made": sum(r["ran_seconds"] is not None for r in rows),
                "runs_answered": sum(r["answered"] for r in rows),
            }
        return result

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

    def proven(self, root, commit=None, *, env=None):
        if commit is None:
            answer = self.status(root, env=env)
        else:
            answer = self.commit_receipts(root, commit)
        return receipt_proof(answer, running=False)


class FakeJin:
    """Jin 2 inventory, with per-test registrations keyed by the covered input snapshot."""

    def __init__(self, clock: FakeClock, tests: dict[str, Check], *, recorded=True, batch_size=60, proc=None):
        self.clock, self.tests = clock, dict(tests)
        self.proc = proc or FakeProc(clock)
        self.recorded, self.batch_size = recorded, batch_size
        self.calls = []
        self.has_store = recorded
        self.files = {}
        self.commits = {}
        self.results = {}
        self.disputed = set()

    def commit(self, root):
        name = f"{len(self.commits) + 1:040x}"
        self.commits[name] = self.commits["HEAD"] = self.files.copy()
        return name

    def start_prove(self, root, *, env, log, nice):
        def run(call):
            proof = self.prove(root, env=call.env)
            return 0, Result(proof["exit"], (json.dumps(proof) + "\n").encode())

        self.proc.programs["cjin"] = run
        return self.proc.start_job(prove_words("cjin"), cwd=str(root), env=env,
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

    def prove(self, root, *, base=None, env=None) -> Proof:
        self.calls.append(("prove", root, base, env))
        # A first refusal creates the store, but only explicit recording admits the project.
        self.has_store = True
        if not self.recorded:
            return self._refusal(3, "Run prove --record for the unrecorded tests")
        # The CLI accepts an unresolved base. Reuse still requires identical test inputs.
        return self._proof(self.files, run=True)

    def proven(self, root, commit=None, *, env=None) -> Proof:
        self.calls.append(("proven", root, commit, env))
        if not self.has_store:
            return self._refusal(4, "no inventory")
        if not self.recorded:
            return Proof(
                exit=1,
                inventory=0,
                answered=0,
                ran=0,
                remaining=0,
                tests=[],
                refusal=None,
                findings=["not proven: no recorded tests"],
                feedback=[],
            )
        if commit is not None and commit not in self.commits:
            return self._refusal(4, f"unknown commit {commit}")
        return self._proof(self.files if commit is None else self.commits[commit], run=False)

    def _refusal(self, code, reason):
        return Proof(
            exit=code, inventory=0, answered=0, ran=0, remaining=0, tests=[], refusal=reason, findings=[], feedback=[]
        )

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
        code = 5 if run and remaining else int(failed or remaining > 0)
        return Proof(
            exit=code,
            inventory=len(self.tests),
            answered=answered,
            ran=ran,
            remaining=remaining,
            tests=rows,
            refusal=None,
            findings=[],
            feedback=[],
        )
