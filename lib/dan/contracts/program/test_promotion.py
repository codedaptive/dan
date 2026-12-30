import copy
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from dan.adapters.ccwko import Ccwko
from dan.adapters.files import LocalFiles
from dan.adapters.proc import ProcAdapter
from dan.contracts.program.correction_cases import CORRECTION_CASES
from dan.contracts.program.promotion_support import (
    ACTION_CASES, CLOSE_EVIDENCE_CASES, FEATURE_CASES, ORDER_STATE_CASES, STORED_RESULTS_CASE, _feature_fixture,
    _seed_fixture,
)
from dan.contracts.program.seed_cut_replay import seed_cut_replay
from dan.fakes.promotion import FakePolicy
from dan.fakes.promotion_cases import promotion_cases
from dan.model.policy_result import PolicyResult
from dan.paths.local_binary import local_binary


_folder = os.environ.get("CCWKO_FIXTURES")
_fixtures = [json.loads(path.read_text()) for path in sorted(Path(_folder).glob("*.json"))] if _folder else []


def _zone_answer(revision, status, result):
    failed = [] if status == "pass" else ["zone-test"]
    requirement = {"requirement": "zone-test", "status": "failed" if failed else "satisfied",
                   "alternatives": [{"name": "zone-test", "revision": revision, "status": status, "result": result}]}
    return {"exit_code": 0, "answer": {"ok": True, "eligible": not failed, "state": "cut",
            "requirements": [requirement], "missing": [], "failed": failed, "held": [], "stale": []}}


_closed = next((fixture for fixture in _fixtures if fixture["name"] == "result_on_closed_order"), None)
if _closed is not None:
    _cut, _valid, _on_cut = _closed["request"][0], _closed["request"][-1], _closed["expected"][0]
    _zone = {**_valid, "name": "zone-test", "evidence": []}
    _evaluate = {"operation": "evaluate", "transition": "zone", "parent": "develop-1.0", "revision": "r1",
                 "scope": "lib", "order": "wo-promo"}
    _fixtures.append({
        "name": "dan_recorded_result_lifecycle",
        "policy": {"transitions": {"zone": {"default": ["zone-test"]}}},
        "results": [],
        "request": [
            _cut,
            {**_zone, "result_id": "z1", "outcome": "fail", "evidence": ["first", "second"]},
            _evaluate,
            {**_zone, "result_id": "z2", "at": "2026-12-26T11:00:00Z", "supersedes": "z1"},
            _evaluate,
            {**_zone, "result_id": "z3", "outcome": "fail", "revision": "r2", "at": "2026-12-26T12:00:00Z"},
            {**_zone, "result_id": "z4", "at": "2026-12-26T13:00:00Z"},
            {**_evaluate, "revision": "r2"},
        ],
        "expected": [
            _on_cut, _on_cut, _zone_answer("r1", "fail", "z1"), _on_cut, _zone_answer("r1", "pass", "z2"),
            _on_cut, _on_cut, _zone_answer("r2", "fail", "z3"),
        ],
    })
    for _changes, _outcome in [
        ({"result_id": ""}, "evidence-missing"),
        ({"result_id": "z2", "at": "not-a-time"}, "bad-time"),
        ({"result_id": "bad/id"}, "bad-id"),
        ({"result_id": "z2", "outcome": "unknown"}, "bad-outcome"),
        ({"outcome": "fail"}, "result-exists"),
        ({"result_id": "z2", "supersedes": "absent"}, "supersedes-unknown"),
        ({"id": "absent", "result_id": "z2"}, "exit 4"),
        ({"result_id": "z2", "missing_store": True}, "exit 5"),
    ]:
        _fixtures.append({
            "name": f"dan_result_refusal_{_outcome}", "policy": {}, "results": [],
            "request": [_cut, _valid, {**_valid, **_changes}],
            "expected": [_on_cut, _on_cut, {"rule": _outcome}],
        })
    _fixtures.append({
        "name": "dan_result_identical_repeat_success", "policy": {}, "results": [],
        "request": [_cut, _valid, _valid],
        "expected": [_on_cut, _on_cut, _on_cut],
    })


_revisions = {"zone-test": "r1", "producer": "producer-r1"}
_revision_cut = {"operation": "cut", "id": "wo-revision", "group": "lib", "goal": "fixture",
                 "done_when": "done", "at": "2026-12-26T09:00:00Z", "actor": "dan"}
_revision_result = {"operation": "result", "id": "wo-revision", "result_id": "z-revision", "name": "zone-test",
                    "outcome": "pass", "revision": "r1", "scope": "lib", "at": "2026-12-26T10:00:00Z",
                    "actor": "dan", "evidence": ["proof"]}
_revision_evaluate = {"operation": "evaluate", "transition": "zone", "parent": "develop-1.0", "revision": "r1",
                      "scope": "lib", "order": "wo-revision", "revision_of": _revisions}
_on_revision_cut = {"state": "cut", "history_entries": 1}
_fixtures.extend([
    {"name": "dan_result_then_evaluate_with_producer_revisions",
     "policy": {"transitions": {"zone": {"default": ["zone-test"]}}}, "results": [],
     "request": [_revision_cut, _revision_result, _revision_evaluate],
     "expected": [_on_revision_cut, _on_revision_cut, _zone_answer("r1", "pass", "z-revision")]},
    {"name": "dan_producer_revisions_evaluate_inline",
     "policy": {"transitions": {"zone": {"default": ["zone-test"]}}},
     "results": [{"id": "z-inline", "name": "zone-test", "outcome": "pass", "revision": "r1",
                  "scope": "lib", "at": "2026-12-26T10:00:00Z", "actor": "dan", "evidence": ["proof"]}],
     "request": [_revision_cut, _revision_evaluate],
     "expected": [_on_revision_cut, _zone_answer("r1", "pass", "z-inline")]},
])


class _RecordingProc(ProcAdapter):
    def run(self, argv, **options):
        if argv[1] == "correction":
            self.correction_input = json.loads(Path(argv[3]).read_bytes())
        self.calls = getattr(self, "calls", []) + [argv]
        self.argv, self.result = argv, super().run(argv, **options)
        return self.result


def _command(binary, *args):
    return subprocess.run([binary, *args], capture_output=True, text=True, check=False)


def _require(binary, verb):
    result = _command(binary, verb)
    output = (result.stdout + result.stderr).lower()
    if result.returncode and any(word in output for word in (
        "unknown command", "unrecognized command", "unrecognized subcommand", "unknown subcommand", "no such command"
    )):
        pytest.skip(f"ccwko lacks {verb}")


def seed_feature(policy, case, store, *, requires_feature=True):
    name, children, _, _ = case
    parent = f"parent-{name}"
    if isinstance(policy, FakePolicy):
        for state, child, dependencies in children:
            if state in ("pushed", "closed"):
                policy.cut(child, store=store, parent=parent, group=child.lower(), goal="fixture", done_when="done",
                           depends_on=dependencies, at="2026-12-26T09:00:00Z", actor="dan",
                           evidence=("seed-evidence",))
    else:
        binary = policy.binary
        if requires_feature:
            _require(binary, "feature")
        _require(binary, "cut")
        for state, _, _ in children:
            for verb in ({"pushed": ("join", "zone-test-pass", "push-verified"),
                          "closed": ("join", "zone-test-pass", "push-verified", "close"),
                          "withdrawn": ("withdraw",)}.get(state, ())):
                _require(binary, verb)

        def execute(*args, at="2026-12-26T09:00:00Z"):
            result = _command(binary, *args, "--store", str(store), "--at", at, "--actor", "dan", "--json")
            output = (result.stdout + result.stderr).lower()
            if "--parent" in args and result.returncode and any(word in output for word in (
                "unknown flag", "unknown option", "unrecognized flag", "unrecognized option",
                "flag provided but not defined", "this command does not take --parent"
            )) and "parent" in output:
                pytest.skip("ccwko cut lacks --parent")
            assert result.returncode == 0, (args, result.stdout, result.stderr)

        execute("cut", parent, "--group", "lib", "--goal", "fixture", "--done-when", "done")
        for state, child, dependencies in sorted(children, key=lambda row: len(row[2])):
            args = ["cut", child, "--parent", parent, "--group", child.lower(), "--goal", "fixture",
                    "--done-when", "done", "--evidence", "seed-evidence"]
            for dependency in dependencies:
                args.extend(("--depends-on", dependency))
            execute(*args)
    for state, child, _ in children:
        if state == "withdrawn" and not isinstance(policy, FakePolicy):
            execute("withdraw", child, "--reason", "fixture", at="2026-12-26T09:01:00Z")
        if state in ("pushed", "closed"):
            policy.report_join(child, store=store, at="2026-12-26T09:01:00Z", actor="dan", revision="r1")
            policy.report_zone_test(child, store=store, at="2026-12-26T09:02:00Z", actor="dan", revision="r1")
            policy.report_push_verified(child, store=store, at="2026-12-26T09:03:00Z", actor="dan",
                                        pushed="r1", remote="r1")
            if state == "closed":
                from dan.model.close_disposition import CloseDisposition

                for result_id, kind, second in (("zone", "zone-test", "10"), ("push", "push-verified", "20")):
                    policy.record_result(child, PolicyResult(result_id, kind, "pass", "r1", child.lower(),
                                         f"2026-12-26T09:03:{second}Z", "dan", ("proof",)), store=store)
                policy.close(child, store=store, at="2026-12-26T09:04:00Z", actor="dan",
                             evidence=("zone", "push"), disposition=CloseDisposition("removed"))


def seed_action(policy, case, store, *verbs):
    if not isinstance(policy, FakePolicy):
        for verb in verbs:
            _require(policy.binary, verb)
    seed_feature(policy, (case["name"], case["seed"], [], False), store,
                 requires_feature="feature" in verbs)


def seed_order_state(policy, case, store):
    from dan.model.close_disposition import CloseDisposition

    state = case["state"]
    if not isinstance(policy, FakePolicy):
        if state in ("missing", "unknown"):
            pytest.skip("synthetic raw record belongs to the fake leg")
        if state == "withdrawn":
            _require(policy.binary, "withdraw")

        def execute(*args, at="2026-12-26T09:00:00Z"):
            result = _command(policy.binary, *args, "--store", str(store), "--at", at, "--actor", "dan", "--json")
            assert result.returncode == 0, (args, result.stdout, result.stderr)
            if case.get("close_evidence_case"):
                assert json.loads(result.stdout)["ok"] is True, (args, result.stdout, result.stderr)

        execute("cut", "state-parent", "--group", "lib", "--goal", "fixture", "--done-when", "done")
        if state != "absent":
            parent = ("--parent", "state-parent") if case["parent"] else ()
            execute("cut", "state-child", "--group", "lib", "--goal", "fixture", "--done-when", "done",
                    "--evidence", "seed-evidence", *parent)
        if state == "withdrawn":
            execute("withdraw", "state-child", "--reason", "fixture", at="2026-12-26T09:01:00Z")
    if state in ("joined", "zone_tested", "pushed", "closed") and (
            state == "closed" or not isinstance(policy, FakePolicy)):
        if isinstance(policy, FakePolicy):
            policy.cut("state-child", store=store, group="lib", goal="fixture", done_when="done",
                       at="2026-12-26T09:00:00Z", actor="dan", evidence=("seed-evidence",))
        policy.report_join("state-child", store=store, at="2026-12-26T09:01:00Z", actor="dan", revision="r1")
        if state in ("zone_tested", "pushed", "closed"):
            policy.report_zone_test("state-child", store=store, at="2026-12-26T09:02:00Z", actor="dan", revision="r1")
        if state in ("pushed", "closed"):
            policy.report_push_verified("state-child", store=store, at="2026-12-26T09:03:00Z", actor="dan",
                                        pushed="r1", remote="r1")
    if state == "closed":
        for step in case["request"][:2]:
            assert policy.record_result("state-child", PolicyResult(step["result_id"], step["name"], step["outcome"],
                                        step["revision"], step["scope"], step["at"], step["actor"],
                                        tuple(step["evidence"])), store=store) is None
        close = case["request"][2]
        disposition = CloseDisposition(close.get("removal", "clean-failed"), close.get("clean_failed", ""))
        closed = policy.close("state-child", store=store, at=close["at"], actor=close["actor"],
                              evidence=tuple(close["evidence"]), disposition=disposition)
        if case.get("close_evidence_case"):
            assert closed["state"] == "closed"
    if isinstance(policy, FakePolicy):
        return case["expected"][-1]["record"]
    if state == "absent":
        return None
    result = _command(policy.binary, "show", "state-child", "--store", str(store), "--json")
    assert result.returncode == 0, (result.stdout, result.stderr)
    answer = json.loads(result.stdout)
    assert answer["ok"] is True
    record = answer["record"]
    if case.get("close_evidence_case") and state == "closed":
        assert record["evidence"] == ["seed-evidence", "zone", "push"]
    if state == "closed" and "clean_failed" in case["request"][2]:
        assert record["history"][-1]["event"]["step"]["close"]["removal"] == {
            "failed": {"error": case["request"][2]["clean_failed"]}}
    print(f"{case['name']}: raw state={record.get('state', '<missing>')!r}")
    return record


@pytest.fixture(params=["ccwko", "fake"])
def promotion_policy(request, promotion_case, tmp_path):
    case = promotion_case
    if isinstance(case, tuple):
        fixture = _feature_fixture(case)
    else:
        fixture = case
    if request.param == "fake":
        fixtures = ([fixture] if isinstance(case, tuple) or "seed" in case or case.get("order_state_case")
                    or case.get("cut_replay") or case.get("stored_results") or case.get("report_case")
                    or fixture["request"][0]["operation"] == "correction" else _fixtures)
        if isinstance(case, tuple):
            fixtures = [*fixtures, _seed_fixture(case[0], case[1])]
        elif "seed" in case:
            fixtures = [*fixtures, _seed_fixture(case["name"], case["seed"])]
        elif case.get("order_state_case") and case["state"] == "closed":
            fixtures = [*fixtures, _seed_fixture(case["name"], [("pushed", "state-child", ())], state_order=True)]
        policy = FakePolicy(fixtures, stores=(tmp_path / "empty-store",))
    else:
        binary = os.environ.get("CCWKO_BINARY", local_binary(os.path.expanduser, os.path.exists, "ccwko"))
        available = (os.path.isfile(binary) and os.access(binary, os.X_OK)) if os.path.isabs(binary) else shutil.which(binary)
        if not available:
            if "CCWKO_BINARY" in os.environ:
                pytest.fail(f"CCWKO_BINARY is not executable: {binary}")
            pytest.skip("ccwko not installed")
        policy = Ccwko(_RecordingProc(), LocalFiles(), binary)
    store = tmp_path / "store"
    if isinstance(case, dict) and case.get("order_state_case"):
        return policy, lambda: seed_order_state(policy, case, store)
    if isinstance(case, dict) and case.get("report_case"):
        if request.param == "fake":
            return policy, None

        def check_wire():
            result = _command(binary, "show", "report-child", "--store", str(store), "--json")
            assert result.returncode == 0, (result.stdout, result.stderr)
            history = json.loads(result.stdout)["record"]["history"]
            steps = [event.get("step", {}) for entry in history
                     if isinstance((event := entry.get("event")), dict)]
            expected = {"join": {"revision": "r1"},
                        "zone_test_pass": {"revision": "r1", "outcome": "passed"},
                        "push_verified": {"pushed": "r1", "remote": "r1"}}
            for name, fields in expected.items():
                matches = [step[name] for step in steps if name in step]
                assert len(matches) == 1, f"missing or differently named {name}: {steps!r}"
                assert isinstance(matches[0], dict), f"malformed {name}: {matches[0]!r}"
                if name == "join":
                    assert matches[0].get("set") is None
                for key, value in fields.items():
                    assert key in matches[0] and matches[0][key] == value, (
                        f"missing or different {name}.{key}: expected {value!r}; payload {matches[0]!r}")

        return policy, check_wire
    if isinstance(case, dict) and case.get("stored_results"):
        (tmp_path / "empty-store").mkdir()
        return policy, case
    if isinstance(case, dict) and case.get("cut_replay"):
        if request.param == "fake":
            return policy, None
        return policy, seed_cut_replay(binary, policy, case, store, _command, _require, seed_feature)
    if not isinstance(case, tuple) and case["request"][0]["operation"] == "correction":
        if request.param == "fake":
            return policy, None
        _require(binary, "correction")

        def check_invocation(value, expected):
            words = policy.proc.argv
            assert words == [binary, "correction", "--input", words[3], "--json"]
            assert policy.proc.correction_input == value
            assert policy.proc.result.returncode == expected.get("exit_code", 0), expected.get("spec")

        return policy, check_invocation
    if isinstance(case, tuple):
        seed_feature(policy, case, store)
    elif "seed" in case:
        if request.param == "fake" and case["name"].startswith("admission-"):
            pytest.skip("ccwko-only group admission")
        name = request.node.originalname
        verbs = {"test_cut": ("feature",) if not case["expected"][0].get("rule") else (),
                 "test_cut_admission": (),
                 "test_add_dependency": ("add-dependency",) +
                 (() if case["expected"][0].get("rule") else ("feature",)),
                 "test_close": ("close", "feature", "result"),
                 "test_cleanup_pending": ("close", "cleanup-pending"),
                 "test_cleanup_resolved": ("close", "cleanup-pending", "cleanup-resolved")}[name]
        seed_action(policy, case, store, *verbs)
        for step in case["request"]:
            if step["operation"] != "result":
                break
            policy.record_result(step["id"], PolicyResult(
                step["result_id"], step["name"], step["outcome"], step["revision"], step["scope"],
                step["at"], step["actor"], tuple(step["evidence"]), step.get("supersedes")), store=store)

    def snapshot():
        if request.param == "fake":
            return None
        return {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in store.rglob("*") if path.is_file()}

    if isinstance(case, tuple) or "seed" in case:
        return policy, snapshot
    if request.param == "fake":
        return policy, None
    probe = subprocess.run([binary, "result"], capture_output=True, text=True, check=False)
    if "unknown command" in (probe.stdout + probe.stderr).lower():
        pytest.skip("ccwko has no result command")

    def ccwko(*words):
        completed = subprocess.run([binary, *words, "--store", str(store), "--json"],
                                   capture_output=True, text=True, check=False)
        assert completed.returncode == 0, completed.stdout + completed.stderr
        answer = json.loads(completed.stdout)
        assert answer["ok"] is True
        return answer

    def lifecycle(step, expected):
        if step["operation"] == "join":
            policy.report_join(step["id"], store=store, at=step["at"], actor=step["actor"],
                               revision=step["revision"], set=step.get("set"))
        elif step["operation"] == "zone-test-pass":
            policy.report_zone_test(step["id"], store=store, at=step["at"], actor=step["actor"],
                                    revision=step["revision"])
        elif step["operation"] == "push-verified":
            policy.report_push_verified(step["id"], store=store, at=step["at"], actor=step["actor"],
                                        pushed=step["pushed"], remote=step["remote"])
        elif step["operation"] != "result":
            words = [step["operation"]]
            if "id" in step:
                words.append(step["id"])
            if step["operation"] == "feature":
                words.append(step["parent"])
            for key, value in step.items():
                if key == "parent" and step["operation"] == "feature":
                    continue
                if key == "removal":
                    words.extend(["--removed"] if value == "removed" else ["--kept", str(value)])
                elif key not in ("operation", "id"):
                    for item in value if isinstance(value, list) else [value]:
                        words.extend(["--" + key.replace("_", "-"), str(item)])
            ccwko(*words)
            if step["operation"] in ("feature", "cleanup-pending"):
                return
        record = ccwko("show", step["id"])["record"]
        assert record["state"] == expected["state"]
        assert len(record["history"]) == expected["history_entries"]
        if "removal" in expected:
            assert record["history"][-1]["event"]["step"]["close"]["removal"] == expected["removal"]

    return policy, lifecycle


@pytest.fixture(params=_fixtures or [None], ids=lambda case: case["name"] if case else "no-fixtures")
def promotion_case(request):
    if request.param is None:
        pytest.skip("no fixtures: CCWKO_FIXTURES does not name a folder with promotion fixtures")
    if request.param == "stored-results":
        return copy.deepcopy(STORED_RESULTS_CASE)
    if isinstance(request.param, str):
        return copy.deepcopy(next(case for case in (*FEATURE_CASES, *ACTION_CASES, *CORRECTION_CASES, *ORDER_STATE_CASES, *CLOSE_EVIDENCE_CASES)
                    if (case[0] if isinstance(case, tuple) else case["name"]) == request.param))
    return copy.deepcopy(request.param)
