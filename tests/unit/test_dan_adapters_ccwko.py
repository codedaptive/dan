# codechi:test zut
import json

import pytest

from dan.adapters.ccwko import Ccwko
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.model.process import Result


@pytest.mark.parametrize("answer", [pytest.param({
    "ok": True, "eligible": False, "transition": "integration", "parent": "develop-1.0", "scope": "lib",
    "state": "closed",
    "requirements": [
        {"requirement": "zone-test", "status": "satisfied", "alternatives": [
            {"name": "zone-test", "revision": "r2", "status": "pass", "result": "zt-2"}]},
        {"requirement": "combined-test|ccjin-proven", "status": "stale", "alternatives": [
            {"name": "combined-test", "revision": "r2", "status": "stale", "result": None},
            {"name": "ccjin-proven", "revision": "r2", "status": "missing", "result": None}]},
    ],
    "missing": [], "failed": [], "held": [], "stale": ["combined-test|ccjin-proven"],
}, id="ineligible-example")])
def test_evaluate_answer(answer):
    clock = FakeClock()
    files = FakeFiles(clock=clock)
    proc = FakeProc(clock)
    calls = []

    def run(invocation):
        argv = invocation.argv
        calls.append((argv, json.loads(files.read_text(argv[argv.index("--policy") + 1])),
                      json.loads(files.read_text(argv[argv.index("--results") + 1]))))
        return 0, Result(0, json.dumps(answer).encode())

    proc.programs["ccwko"] = run
    policy = {"transitions": {"integration": {"default": ["zone-test"]}}}
    results = [{"id": "zt-2", "name": "zone-test", "outcome": "pass"}]
    evaluated = Ccwko(proc, files, "ccwko").evaluate(
        "integration", "develop-1.0", "r2", "lib", policy, results, revisions={"approval": "C1"},
        order="wo-promo", store="private-store")
    assert evaluated.eligible is False
    assert evaluated.state == "closed"
    assert evaluated.requirements == ("zone-test", "combined-test|ccjin-proven")
    assert evaluated.missing == ()
    assert evaluated.failed == ()
    assert evaluated.held == ()
    assert evaluated.stale == ("combined-test|ccjin-proven",)
    assert evaluated.reasons == (
        ({"name": "zone-test", "revision": "r2", "status": "pass", "result": "zt-2"},),
        ({"name": "combined-test", "revision": "r2", "status": "stale", "result": None},
         {"name": "ccjin-proven", "revision": "r2", "status": "missing", "result": None}),
    )
    assert len(calls) == 1
    argv, written_policy, written_results = calls[0]
    assert argv[:2] == ("ccwko", "evaluate")
    assert all(pair in list(zip(argv, argv[1:])) for pair in [
        ("--transition", "integration"), ("--parent", "develop-1.0"), ("--revision", "r2"),
        ("--revision-of", "approval=C1"), ("--scope", "lib"), ("--order", "wo-promo"),
        ("--store", "private-store"),
    ])
    assert "--json" in argv
    assert written_policy == {"transitions": {"integration": {"default": ["zone-test"]}}}
    assert written_results == [{"id": "zt-2", "name": "zone-test", "outcome": "pass"}]


@pytest.mark.parametrize("code,stdout,outcome", [
    pytest.param(3, b'{"rule":"bad-policy"}', "bad-policy", id="bad-policy"),
    pytest.param(3, b'{"rule":"transition-unknown"}', "transition-unknown", id="transition-unknown"),
    pytest.param(3, b'{"rule":"bad-results"}', "bad-results", id="bad-results"),
    pytest.param(4, b'{"ok":false}', "exit 4", id="unknown-order"),
    pytest.param(5, b'{"ok":false}', "exit 5", id="missing-store"),
    pytest.param(2, b"", "exit 2", id="exit-without-rule"),
    pytest.param(0, b'{"ok":false}', "ok-false", id="ok-false"),
    pytest.param(0, b"not json", "unreadable-json", id="not-json"),
    pytest.param(None, b"", "missing-binary", id="missing-binary"),
])
def test_evaluate_fault(code, stdout, outcome):
    clock = FakeClock()
    files = FakeFiles(clock=clock)
    proc = FakeProc(clock)
    if code is not None:
        proc.programs["ccwko"] = lambda invocation: (0, Result(code, stdout))
    with pytest.raises(PolicyFault) as error:
        Ccwko(proc, files, "ccwko").evaluate("integration", "develop-1.0", "r2", "lib", {}, [],
                                              order="wo-promo", store="private-store")
    assert error.value.outcome == outcome


@pytest.mark.parametrize("code,stdout,outcome", [
    pytest.param(0, b'{"ok":true}', None, id="record-superseding-result"),
    pytest.param(3, b'{"ok":false,"rule":"evidence-missing"}', "evidence-missing", id="evidence-missing"),
    pytest.param(3, b'{"ok":false,"rule":"bad-time"}', "bad-time", id="bad-time"),
    pytest.param(3, b'{"ok":false,"rule":"bad-id"}', "bad-id", id="bad-id"),
    pytest.param(3, b'{"ok":false,"rule":"bad-outcome"}', "bad-outcome", id="bad-outcome"),
    pytest.param(3, b'{"ok":false,"rule":"result-exists"}', "result-exists", id="result-exists"),
    pytest.param(3, b'{"ok":false,"rule":"supersedes-unknown"}', "supersedes-unknown", id="supersedes-unknown"),
    pytest.param(4, b'{"ok":false}', "exit 4", id="unknown-order"),
    pytest.param(5, b'{"ok":false}', "exit 5", id="missing-store"),
])
def test_record_result(code, stdout, outcome):
    clock = FakeClock()
    files = FakeFiles(clock=clock)
    proc = FakeProc(clock)
    calls = []

    def run(invocation):
        calls.append(invocation.argv)
        return 0, Result(code, stdout)

    proc.programs["ccwko"] = run
    policy = Ccwko(proc, files, "ccwko")
    result = PolicyResult("z2", "zone-test", "pass", "r2", "lib", "2026-12-26T10:00:00Z", "dan",
                          ("first", "second"), "z1")
    if outcome is None:
        assert policy.record_result("wo-promo", result, store="private-store") is None
    else:
        with pytest.raises(PolicyFault) as error:
            policy.record_result("wo-promo", result, store="private-store")
        assert error.value.outcome == outcome
    assert len(calls) == 1
    argv = calls[0]
    assert argv[:3] == ("ccwko", "result", "wo-promo")
    assert all(pair in list(zip(argv, argv[1:])) for pair in [
        ("--result-id", "z2"), ("--name", "zone-test"), ("--outcome", "pass"), ("--revision", "r2"),
        ("--scope", "lib"), ("--at", "2026-12-26T10:00:00Z"), ("--actor", "dan"),
        ("--evidence", "first"), ("--evidence", "second"), ("--supersedes", "z1"),
        ("--store", "private-store"),
    ])
    assert argv.count("--evidence") == 2
    assert "--json" in argv
