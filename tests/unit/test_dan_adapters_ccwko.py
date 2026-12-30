# codechi:test zut
import inspect
import json
from collections import Counter
from pathlib import Path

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
@pytest.mark.parametrize("revisions,expected_revisions", [
    pytest.param(None, (), id="no-revisions"),
    pytest.param({}, (), id="empty-revisions"),
    pytest.param({"approval": "C1", "producer": "C2"}, ("approval=C1", "producer=C2"), id="producer-revisions"),
])
@pytest.mark.parametrize("store", [pytest.param("private-store", id="str-store"),
                                   pytest.param(Path("private-store"), id="path-store")])
def test_evaluate_answer(answer, revisions, expected_revisions, store):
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
        "integration", "develop-1.0", "r2", "lib", policy, results,
        order="wo-promo", store=store, **({} if revisions is None else {"revisions": revisions}))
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
        ("--scope", "lib"), ("--order", "wo-promo"),
        ("--store", "private-store"),
    ])
    assert tuple(argv[i + 1] for i, word in enumerate(argv) if word == "--revision-of") == expected_revisions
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
@pytest.mark.parametrize("store", [pytest.param("private-store", id="str-store"),
                                   pytest.param(Path("private-store"), id="path-store")])
def test_record_result(code, stdout, outcome, store):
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
        assert "revisions" not in inspect.signature(policy.record_result).parameters
        assert policy.record_result("wo-promo", result, store=store) is None
    else:
        with pytest.raises(PolicyFault) as error:
            policy.record_result("wo-promo", result, store=store)
        assert error.value.outcome == outcome
    assert len(calls) == 1
    assert calls[0] == (
        "ccwko", "result", "wo-promo", "--result-id", "z2", "--name", "zone-test", "--outcome", "pass",
        "--revision", "r2", "--scope", "lib", "--at", "2026-12-26T10:00:00Z", "--actor", "dan",
        "--evidence", "first", "--evidence", "second", "--supersedes", "z1", "--store", "private-store", "--json",
    )


def _argv_probe(answer, code=0):
    clock = FakeClock()
    proc = FakeProc(clock)
    captured = []

    def run(invocation):
        captured.append(invocation.argv)
        return 0, Result(code, json.dumps(answer).encode())

    proc.programs["ccwko"] = run
    return Ccwko(proc, FakeFiles(clock=clock), "ccwko"), captured


def _assert_argv(captured, verb, order, options, switches=("--json",)):
    assert len(captured) == 1
    argv = list(captured[0])
    assert argv.pop(0) == "ccwko"
    assert argv.pop(0) == verb
    if order is not None:
        assert argv.pop(0) == order
    for switch in switches:
        assert argv.count(switch) == 1
        argv.remove(switch)
    assert Counter(zip(argv[::2], argv[1::2], strict=True)) == Counter(options)


@pytest.mark.parametrize("group,parent,dependencies,evidence,attempt_of,refusal", [
    pytest.param("lib", "parent", ("producer-a", "producer-b"), ("e1", "e2"), None, None, id="repeated-flags"),
    pytest.param("lib", None, (), (), None, None, id="ordinary-cut"),
    pytest.param("lib", "parent", (), (), "child-01", None, id="successor"),
    pytest.param(None, None, (), (), None, None, id="groupless-parent"),
    pytest.param(None, "parent", (), (), None, "group-required", id="groupless-child-refused"),
])
def test_cut_argv(group, parent, dependencies, evidence, attempt_of, refusal):
    policy, captured = _argv_probe({"ok": True, "record": {"id": "child", "state": "cut"}})
    kwargs = dict(store="/store", group=group, goal="goal", done_when="done",
                  at="2026-12-26T09:00:00Z", actor="dan", parent=parent, depends_on=dependencies,
                  evidence=evidence, **({"attempt_of": attempt_of} if attempt_of else {}))
    if refusal:
        try:
            with pytest.raises(PolicyFault) as error:
                policy.cut("child", **kwargs)
        finally:
            assert captured == []
        assert error.value.outcome == refusal
        return
    assert policy.cut("child", **kwargs) == {"id": "child", "state": "cut"}
    options = [("--store", "/store"), ("--goal", "goal"), ("--done-when", "done"),
               ("--at", "2026-12-26T09:00:00Z"), ("--actor", "dan")]
    options += [("--group", group)] if group is not None else []
    options += [("--parent", parent)] if parent else []
    options += [("--attempt-of", attempt_of)] if attempt_of else []
    options += [("--depends-on", item) for item in dependencies]
    options += [("--evidence", item) for item in evidence]
    _assert_argv(captured, "cut", "child", options)


@pytest.mark.parametrize("code,answer,outcome,raw", [
    pytest.param(3, {"ok": False, "rule": "id-clash"}, "id-clash", "id-clash", id="id-clash"),
    pytest.param(4, {"ok": False, "error": "not-found"}, "not-found", "not-found", id="not-found"),
])
def test_cut_refusal(code, answer, outcome, raw):
    policy, _ = _argv_probe(answer, code)
    with pytest.raises(PolicyFault) as error:
        policy.cut("child", store="/store", group="lib", goal="goal", done_when="done",
                   at="2026-12-26T09:00:00Z", actor="dan", parent="parent")
    assert error.value.outcome == outcome
    assert raw in error.value.detail


@pytest.mark.parametrize("code,answer,expected", [
    pytest.param(0, {"ok": True, "record": {"id": "child", "group": "lib", "parent": "feature",
                 "goal": "ship", "done_when": "done", "attempt_of": "previous",
                 "dependencies": ["one", "two"]}},
                 ("child", "lib", "feature", "ship", "done", "previous", ("one", "two")), id="all-fields"),
    pytest.param(0, {"ok": True, "record": {"id": "child", "group": "lib", "parent": None,
                 "goal": "ship", "done_when": "done", "attempt_of": None, "dependencies": []}},
                 ("child", "lib", None, "ship", "done", None, ()), id="null-optionals"),
    pytest.param(0, {"ok": True, "record": {"id": "child", "group": "lib", "goal": "ship", "done_when": "done"}},
                 ("child", "lib", None, "ship", "done", None, ()), id="absent-optionals"),
    pytest.param(4, {"ok": False, "error": "not-found"}, None, id="not-found"),
    pytest.param(5, {"ok": False, "error": "store-unavailable"}, "fault", id="store-fault"),
    pytest.param(0, {"ok": True, "record": {"id": "child"}}, "fault", id="malformed-record"),
    pytest.param(0, "not-an-object", "fault", id="malformed-answer"),
])
@pytest.mark.parametrize("store", ["private-store", Path("private-store")], ids=["str", "path"])
def test_order_argv(code, answer, expected, store):
    from dan.model.order_identity import OrderIdentity

    policy, captured = _argv_probe(answer, code)
    if expected == "fault":
        with pytest.raises(PolicyFault):
            policy.order("child", store=store)
    elif expected is None:
        assert policy.order("child", store=store) is None
    else:
        assert policy.order("child", store=store) == OrderIdentity(*expected)
    assert captured == [("ccwko", "show", "child", "--store", "private-store", "--json")]


@pytest.mark.parametrize("code,answer,expected", [
    (0, {"ok": True, "record": {"state": "cut"}}, "open"),
    (0, {"ok": True, "record": {"state": "closed"}}, "closed"),
    (0, {"ok": True, "record": {"state": "withdrawn"}}, "withdrawn"),
    (4, {"ok": False, "error": "not-found"}, "absent"),
    (0, {"ok": True, "record": {"id": "child"}}, "fault"),
    (0, {"ok": True, "record": {"state": "open"}}, "fault"),
    (0, {"ok": True, "record": {"state": "absent"}}, "fault"),
])
@pytest.mark.parametrize("store", ["private-store", Path("private-store")], ids=["str", "path"])
def test_order_state_argv(code, answer, expected, store):
    policy, captured = _argv_probe(answer, code)
    if expected == "fault":
        with pytest.raises(PolicyFault) as error:
            policy.order_state("child", store=store)
        assert error.value.outcome == "unreadable-json"
    else:
        assert policy.order_state("child", store=store) == expected
    assert captured == [("ccwko", "show", "child", "--store", "private-store", "--json")]


@pytest.mark.parametrize("code,answer,expected", [
    pytest.param(0, {"ok": True, "record": {"evidence": ["seed", "b", "a"], "history": [
        {"event": {"step": {"cut": {}}}, "evidence": ["seed"]},
        {"event": {"step": {"close": {}}}, "evidence": ["b", "a"]},
    ]}}, ("b", "a"), id="closed"),
    pytest.param(4, {"ok": False, "error": "not-found"}, "absent", id="absent"),
    pytest.param(0, {"ok": True, "record": {"history": []}}, "no-close", id="no-close"),
    pytest.param(0, {"ok": True, "record": {"history": [
        {"event": {"step": {"close": {}}}, "evidence": ["a"]},
        {"event": {"step": {"close": {}}}, "evidence": ["b"]},
    ]}}, "ambiguous-close", id="ambiguous"),
    pytest.param(0, {"ok": True, "record": {"history": [
        {"event": {"step": {"close": {}}}, "evidence": ["a", 2]},
    ]}}, "malformed", id="malformed"),
])
@pytest.mark.parametrize("store", ["private-store", Path("private-store")], ids=["str", "path"])
def test_close_evidence_argv(code, answer, expected, store):
    policy, captured = _argv_probe(answer, code)
    if isinstance(expected, str):
        with pytest.raises(PolicyFault) as error:
            policy.close_evidence("child", store=store)
        assert error.value.outcome == expected
    else:
        assert policy.close_evidence("child", store=store) == expected
    assert captured == [("ccwko", "show", "child", "--store", "private-store", "--json")]


@pytest.mark.parametrize("kind,code,stdout,expected", [
    pytest.param("folder", 0, b"not json", "malformed", id="invalid-json"),
    pytest.param("folder", 0, b'{"ok":true,"record":{}}', "malformed", id="missing-results"),
    pytest.param("folder", 0, b'{"ok":true,"record":{"results":{}}}', "malformed", id="results-not-list"),
    pytest.param("folder", 0, b'{"ok":true,"record":{"results":[{"id":"incomplete"}]}}',
                 "malformed", id="incomplete-result"),
    pytest.param("folder", 0, b"{}", "malformed", id="malformed-envelope"),
    pytest.param("folder", 0, b'{"ok":false,"error":"torn"}', "torn", id="exit-zero-refusal"),
    pytest.param("missing", 0, b"", "missing-store", id="missing-folder"),
    pytest.param("folder", 5, b'{"ok":false,"error":"access","reason":"permission denied"}',
                 "access", id="access-denied"),
    pytest.param("file", 5, b'{"ok":false,"error":"access","reason":"not a directory"}',
                 "access", id="wrong-kind"),
    pytest.param("folder", 5, b'{"ok":false,"error":"torn"}', "torn", id="torn"),
    pytest.param("folder", 5, b'{"ok":false,"error":"io"}', "io", id="io"),
    pytest.param("folder", 5, b'{"ok":false,"error":"access","reason":"store missing"}',
                 "access", id="misleading-access-reason"),
])
def test_stored_results_adapter(kind, code, stdout, expected):
    clock = FakeClock()
    files = FakeFiles(clock=clock)
    proc = FakeProc(clock)
    captured = []
    store = Path("private-store")
    if kind == "folder":
        files.ensure_folder(store)
    elif kind == "file":
        files.write_text(store, "not a directory")

    def run(invocation):
        captured.append(invocation.argv)
        return 0, Result(code, stdout)

    proc.programs["ccwko"] = run
    policy = Ccwko(proc, files, "ccwko")
    if expected in ("access", "torn", "io"):
        with pytest.raises(PolicyFault) as fault:
            policy.stored_results("child", store=store)
        assert fault.value.outcome == expected
    else:
        answer = policy.stored_results("child", store=store)
        from dan.model.stored_results import StoredResults

        assert isinstance(answer, StoredResults)
        assert answer.state == expected
        assert answer.results == ()
        assert answer.detail
    assert captured == ([] if kind == "missing" else [
        ("ccwko", "show", "child", "--store", "private-store", "--json")])
    if kind == "missing":
        assert not files.exists(store)


@pytest.mark.parametrize("answer,expected", [
    pytest.param({"ok": True, "number": 2, "successor": "part-02", "disposition": "issue", "replay": True},
                 (2, "part-02", "issue", True), id="saved-outcome"),
    pytest.param({"ok": True, "number": "2", "successor": "part-02", "disposition": "issue", "replay": True},
                 None, id="malformed-number"),
    pytest.param({"ok": True, "number": 2, "successor": "part-02", "disposition": "issue"},
                 None, id="missing-replay"),
])
def test_correction_argv(answer, expected):
    from dan.model.correction_input import CorrectionInput
    from dan.model.rejection import Rejection

    clock = FakeClock()
    files = FakeFiles(clock=clock)
    proc = FakeProc(clock)
    calls = []

    def run(invocation):
        argv = invocation.argv
        calls.append((argv, json.loads(files.read_text(argv[argv.index("--input") + 1]))))
        return 0, Result(0, json.dumps(answer).encode())

    proc.programs["ccwko"] = run
    rejection = Rejection("part-01", "submission-1", "rev-1", ("proof",), "2026-12-26T09:00:00Z",
                          number=2, disposition="issue")
    correction = CorrectionInput("part", "submission-1", "part-01", "rev-1", 2, (rejection,))
    if expected is None:
        with pytest.raises(PolicyFault) as error:
            Ccwko(proc, files, "ccwko").correction(correction)
        assert error.value.outcome == "unreadable-json"
    else:
        result = Ccwko(proc, files, "ccwko").correction(correction)
        assert (result.number, result.successor, result.disposition, result.replay) == expected
    assert len(calls) == 1
    argv, payload = calls[0]
    assert argv[:2] == ("ccwko", "correction")
    assert len(argv) == 5 and argv[2] == "--input" and argv[4] == "--json"
    assert payload == {"root": "part", "submission_id": "submission-1", "attempt_of": "part-01",
                       "revision": "rev-1", "threshold": 2, "history": [
                           {"submission_id": "submission-1", "revision": "rev-1", "evidence": ["proof"],
                            "at": "2026-12-26T09:00:00Z", "number": 2, "disposition": "issue"}]}


def test_feature_argv():
    policy, captured = _argv_probe({"ok": True, "parent": "parent", "children": [], "parent_ready": False})
    policy.feature("parent", store="/store")
    _assert_argv(captured, "feature", "parent", [("--store", "/store")])


@pytest.mark.parametrize("evidence,code,answer", [
    pytest.param(("e1", "e2"), 0, {"ok": True, "record": {"id": "consumer", "state": "cut"}}, id="added"),
    pytest.param((), 3, {"ok": False, "rule": "transition-not-allowed"}, id="terminal-refused"),
])
def test_add_dependency_argv(evidence, code, answer):
    policy, captured = _argv_probe(answer, code)
    args = dict(store="/store", at="2026-12-26T09:00:00Z", actor="dan", evidence=evidence)
    if code:
        with pytest.raises(PolicyFault) as error:
            policy.add_dependency("consumer", "producer", **args)
        assert error.value.outcome == "transition-not-allowed"
    else:
        policy.add_dependency("consumer", "producer", **args)
    _assert_argv(captured, "add-dependency", "consumer", [
        ("--store", "/store"), ("--depends-on", "producer"), ("--at", "2026-12-26T09:00:00Z"),
        ("--actor", "dan"), *(("--evidence", item) for item in evidence)])


@pytest.mark.parametrize("kind,error,kept,evidence,words,refusal", [
    pytest.param("removed", "", (), ("e1", "e2"), ("--removed",), None, id="removed"),
    pytest.param("kept", "", ("local.txt", "scratch.db"), ("e1", "e2"),
                 ("--kept", "local.txt", "--kept", "scratch.db"), None, id="kept-in-order"),
    pytest.param("clean-failed", "busy", (), ("e1", "e2"), ("--clean-failed", "busy"), None, id="failed-cleanup"),
    pytest.param("removed", "", (), ("e1", "missing"), (), "close-evidence-unresolved", id="evidence-guard-first"),
])
def test_close_argv(kind, error, kept, evidence, words, refusal):
    policy, captured = _argv_probe({"ok": True, "record": {"id": "child", "state": "closed"}})
    from dan.model.close_disposition import CloseDisposition

    policy.files.ensure_folder(Path("/store"))
    results = [PolicyResult(result_id, name, "pass", "r1", "lib", "2026-12-26T09:00:00Z", "dan", ("proof",)).to_json()
               for result_id, name in (("e1", "zone-test"), ("e2", "push-verified"))]

    def run(invocation):
        captured.append(invocation.argv)
        record = {"results": results} if invocation.argv[1] == "show" else {"id": "child", "state": "closed"}
        return 0, Result(0, json.dumps({"ok": True, "record": record}).encode())

    policy.proc.programs["ccwko"] = run
    args = dict(store="/store", at="2026-12-26T09:00:00Z", actor="dan", evidence=evidence)
    if refusal:
        with pytest.raises(PolicyFault) as fault:
            policy.close("child", disposition=CloseDisposition(kind, error, kept), **args)
        assert fault.value.outcome == refusal
        assert captured == [("ccwko", "show", "child", "--store", "/store", "--json")]
    else:
        policy.close("child", disposition=CloseDisposition(kind, error, kept), **args)
        assert captured == [
            ("ccwko", "show", "child", "--store", "/store", "--json"),
            ("ccwko", "close", "child", *words, "--store", "/store", "--at", "2026-12-26T09:00:00Z",
             "--actor", "dan", "--evidence", "e1", "--evidence", "e2", "--json"),
        ]


def test_cleanup_pending_argv():
    policy, captured = _argv_probe({"ok": True, "pending": []})
    policy.cleanup_pending(store="/store")
    _assert_argv(captured, "cleanup-pending", None, [("--store", "/store")])


def test_cleanup_resolved_argv():
    policy, captured = _argv_probe({"ok": True, "record": {"id": "child", "state": "closed"}})
    policy.cleanup_resolved("child", store="/store", at="2026-12-26T09:00:00Z", actor="dan", evidence=("e1", "e2"))
    _assert_argv(captured, "cleanup-resolved", "child", [("--store", "/store"), ("--at", "2026-12-26T09:00:00Z"),
                 ("--actor", "dan"), ("--evidence", "e1"), ("--evidence", "e2")])


@pytest.mark.parametrize("set_name,rule", [
    pytest.param(None, None, id="join-without-set"),
    pytest.param("batch-1", None, id="join-with-set"),
    pytest.param(None, "transition-not-allowed", id="join-refused"),
])
def test_report_join_argv(set_name, rule):
    record = {"id": "child", "state": "joined"}
    policy, captured = _argv_probe({"ok": False, "rule": rule} if rule else {"ok": True, "record": record},
                                   3 if rule else 0)
    if rule:
        with pytest.raises(PolicyFault) as fault:
            policy.report_join("child", store="/store", at="2026-12-26T09:00:00Z", actor="dan", revision="rev-1", set=set_name)
        assert fault.value.outcome == rule
    else:
        assert policy.report_join("child", store="/store", at="2026-12-26T09:00:00Z", actor="dan", revision="rev-1", set=set_name) == record
    assert captured == [("ccwko", "join", "child", "--revision", "rev-1",
                         *(("--set", set_name) if set_name is not None else ()), "--store", "/store",
                         "--at", "2026-12-26T09:00:00Z", "--actor", "dan", "--json")]


@pytest.mark.parametrize("rule", [
    pytest.param(None, id="zone-test-passed"),
    pytest.param("transition-not-allowed", id="zone-test-refused"),
])
def test_report_zone_test_argv(rule):
    record = {"id": "child", "state": "zone_tested"}
    policy, captured = _argv_probe({"ok": False, "rule": rule} if rule else {"ok": True, "record": record},
                                   3 if rule else 0)
    if rule:
        with pytest.raises(PolicyFault) as fault:
            policy.report_zone_test("child", store="/store", at="2026-12-26T09:00:00Z", actor="dan", revision="rev-1")
        assert fault.value.outcome == rule
    else:
        assert policy.report_zone_test("child", store="/store", at="2026-12-26T09:00:00Z", actor="dan", revision="rev-1") == record
    assert captured == [("ccwko", "zone-test-pass", "child", "--revision", "rev-1", "--outcome", "passed",
                         "--store", "/store", "--at", "2026-12-26T09:00:00Z", "--actor", "dan", "--json")]


@pytest.mark.parametrize("rule", [
    pytest.param(None, id="push-verified"),
    pytest.param("transition-not-allowed", id="push-refused"),
])
def test_report_push_verified_argv(rule):
    record = {"id": "child", "state": "pushed"}
    policy, captured = _argv_probe({"ok": False, "rule": rule} if rule else {"ok": True, "record": record},
                                   3 if rule else 0)
    if rule:
        with pytest.raises(PolicyFault) as fault:
            policy.report_push_verified("child", store="/store", at="2026-12-26T09:00:00Z", actor="dan",
                                        pushed="rev-1", remote="origin")
        assert fault.value.outcome == rule
    else:
        assert policy.report_push_verified("child", store="/store", at="2026-12-26T09:00:00Z", actor="dan",
                                        pushed="rev-1", remote="origin") == record
    assert captured == [("ccwko", "push-verified", "child", "--pushed", "rev-1", "--remote", "origin",
                         "--store", "/store", "--at", "2026-12-26T09:00:00Z", "--actor", "dan", "--json")]


@pytest.mark.parametrize("code,answer,expected,fault", [
    pytest.param(0, {"ok": True, "record": {"history": [
        {"event": {"step": {"cut": {}}}},
        {"event": {"step": {"join": {"revision": "rev-1", "set": "batch-1"}}}},
        {"event": {"step": {"zone_test_pass": {"revision": "rev-1", "outcome": "passed"}}}},
        {"event": {"step": {"push_verified": {"pushed": "rev-1", "remote": "origin"}}}},
    ]}}, (("join", {"revision": "rev-1", "set": "batch-1"}),
          ("zone-test-pass", {"revision": "rev-1", "outcome": "passed"}),
          ("push-verified", {"pushed": "rev-1", "remote": "origin"})), None, id="history-order-and-filter"),
    pytest.param(0, {"ok": True, "record": {"history": [
        {"event": {"step": {"join": {"revision": "rev-1"}}}}]}},
        (("join", {"revision": "rev-1", "set": None}),), None, id="join-omitted-set"),
    pytest.param(0, {"ok": True, "record": {"history": [
        {"event": {"step": {"zone_test_pass": {"revision": "rev-1"}}}}]}},
        (("zone-test-pass", {"revision": "rev-1", "outcome": None}),), None, id="test-omitted-outcome"),
    pytest.param(0, {"ok": True, "record": {"history": [
        {"event": {"step": {"push_verified": {"pushed": "rev-1"}}}}]}},
        (("push-verified", {"pushed": "rev-1", "remote": None}),), None, id="push-omitted-remote"),
    pytest.param(0, {"ok": True, "record": {"history": [
        {"event": {"step": {"join": {"revision": "good"}}}},
        {"id": "bad-entry", "event": {"step": {"join": {"set": "batch-1"}}}}]}},
        None, "malformed", id="join-missing-revision"),
    pytest.param(0, {"ok": True, "record": {"history": [
        {"event": {"step": {"join": {"revision": "good"}}}},
        {"id": "bad-entry", "event": {"step": {"zone_test_pass": {"outcome": "passed"}}}}]}},
        None, "malformed", id="test-missing-revision"),
    pytest.param(0, {"ok": True, "record": {"history": [
        {"event": {"step": {"join": {"revision": "good"}}}},
        {"id": "bad-entry", "event": {"step": {"push_verified": {"remote": "origin"}}}}]}},
        None, "malformed", id="push-missing-pushed"),
    pytest.param(4, {"ok": False, "error": "not-found"}, None, "absent", id="absent-order"),
    pytest.param(0, None, None, "unreadable-json", id="unreadable-json"),
    pytest.param(0, {"ok": True, "record": {"history": [
        {"event": {"step": {"join": {"revision": "good"}}}},
        {"id": "bad-entry", "event": {"step": {"join": "broken"}}}]}},
        None, "malformed", id="malformed-entry"),
])
def test_lifecycle_facts_argv(code, answer, expected, fault):
    policy, captured = _argv_probe(answer, code)
    if answer is None:
        def run(invocation):
            captured.append(invocation.argv)
            return 0, Result(0, b"not json")
        policy.proc.programs["ccwko"] = run
    if fault:
        with pytest.raises(PolicyFault) as error:
            policy.lifecycle_facts("child", store="/store")
        assert error.value.outcome == fault
        if fault == "malformed":
            assert "bad-entry" in error.value.detail
    else:
        facts = policy.lifecycle_facts("child", store="/store")
        from dan.model.lifecycle_fact import LifecycleFact
        assert facts == tuple(LifecycleFact(kind=kind, **values) for kind, values in expected)
    assert captured == [("ccwko", "show", "child", "--store", "/store", "--json")]
