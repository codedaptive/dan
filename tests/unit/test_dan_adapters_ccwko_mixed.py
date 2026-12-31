# codechi:test zut
import json
from pathlib import Path

import pytest

from dan.adapters.ccwko import Ccwko
from dan.adapters.ccwko_lib import CcwkoLib
from dan.adapters.ccwko_mixed import CcwkoMixed
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.model.close_disposition import CloseDisposition
from dan.model.correction_input import CorrectionInput
from dan.model.correction_result import CorrectionResult
from dan.model.feature import Feature
from dan.model.lifecycle_fact import LifecycleFact
from dan.model.order_identity import OrderIdentity
from dan.model.pending_cleanup import PendingCleanup
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.model.process import Result
from dan.model.promotion import Evaluation
from dan.model.stored_results import StoredResults

STORE = "private-store"
AT = "2026-12-26T09:00:00Z"
WHO = {"at": AT, "actor": "dan"}
READ = {"store": Path(STORE)}
PLACE = {**READ, **WHO}
CUT = {**PLACE, "group": "lib", "goal": "ship", "done_when": "done"}
SENT = {"group": "lib", "goal": "ship", "done_when": "done", **WHO, "declared_paths": (), "partners": None,
        "folder": None}
RESULT = PolicyResult("z2", "zone-test", "pass", "r2", "lib", AT, "dan", ("proof",), "z1")
POLICY = {"transitions": {"zone": {"default": ["zone-test"]}}}
ASK = ("zone", "develop-1.0", "r2", "lib", POLICY, [{"id": "z2"}])
ASKED = {"transition": "zone", "parent": "develop-1.0", "revision": "r2", "scope": "lib", "policy_json": POLICY,
         "results_json": [{"id": "z2"}]}
VERDICT = {"eligible": True, "requirements": [{"requirement": "zone-test", "alternatives": [{"name": "zone-test"}]}],
           "missing": [], "failed": [], "held": [], "stale": []}
EVALUATED = Evaluation(True, ("zone-test",), (), (), (), (), (({"name": "zone-test"},),))
RECORD = {"id": "child"}


class NativeError(Exception):
    def __init__(self, reason, rule=None, kind=None):
        super().__init__(reason)
        self.reason, self.rule, self.kind = reason, rule, kind


class Native:
    RuleError = type("RuleError", (NativeError,), {})
    NotFoundError = type("NotFoundError", (NativeError,), {})
    UsageError = type("UsageError", (NativeError,), {})
    StoreError = type("StoreError", (NativeError,), {})

    def __init__(self, answer, error):
        self.answer, self.error, self.calls = answer, error, []

    def __getattr__(self, name):
        def call(*args, **kwargs):
            self.calls.append((name, args, kwargs))
            if self.error is not None:
                raise self.error
            return self.answer
        return call


def _mixed(answers=None, answer=None, error=None):
    clock = FakeClock()
    files = FakeFiles(clock=clock)
    files.ensure_folder(Path(STORE))
    proc = FakeProc(clock)
    calls = []

    def run(invocation):
        calls.append(invocation.argv)
        code, body = answers[invocation.argv[1]]
        return 0, Result(code, json.dumps(body).encode())

    proc.programs["ccwko"] = run
    native = Native(answer, error)
    bound = CcwkoLib(native, feature_from_answer=Feature.from_answer, pending_from_answer=PendingCleanup.from_answer,
                     evaluation_from_answer=Evaluation.from_answer, fault=PolicyFault)
    return CcwkoMixed(cli=Ccwko(proc, files, "ccwko"), native=bound), native, calls


def _native(method, args, kwargs, answer, sent_method, sent_args, sent, expected):
    return pytest.param(method, args, kwargs, answer, (sent_method, sent_args, sent), expected, id=method)


@pytest.mark.parametrize("method,args,kwargs,answer,call,expected", [
    _native("evaluate", ASK, {}, VERDICT,
            "evaluate", (), {**ASKED, "revision_of": None, "order": None, "store": None}, EVALUATED),
    _native("evaluate", ASK, {"revisions": {"zone-test": "r1"}, "order": "child", "store": Path(STORE)}, VERDICT,
            "evaluate", (), {**ASKED, "revision_of": {"zone-test": "r1"}, "order": "child", "store": STORE}, EVALUATED),
    _native("record_result", ("child", RESULT), {"store": Path(STORE)}, RECORD,
            "record_result", (STORE, "child"),
            {"result_id": "z2", "name": "zone-test", "outcome": "pass", "revision": "r2", "scope": "lib", **WHO,
             "evidence": ("proof",), "supersedes": "z1"}, None),
    _native("cut", ("child",), {**CUT, "parent": "feature", "depends_on": ("one", "two"), "evidence": ("e1",),
                                "attempt_of": "previous", "declared_paths": ("lib/dan", "tests/unit"),
                                "partners": [], "folder": "wo/shared/child"}, RECORD,
            "cut", (STORE, "child"), {**SENT, "parent": "feature", "dependencies": ("one", "two"),
                                      "evidence": ("e1",), "attempt_of": "previous",
                                      "declared_paths": ("lib/dan", "tests/unit"), "partners": [],
                                      "folder": "wo/shared/child"}, RECORD),
    _native("cut", ("child",), {**CUT, "group": None}, RECORD,
            "cut", (STORE, "child"),
            {**SENT, "group": None, "parent": None, "dependencies": (), "evidence": (), "attempt_of": None}, RECORD),
    _native("feature", ("parent",), {"store": Path(STORE)},
            {"parent": "parent", "children": [], "parent_ready": False},
            "feature", (STORE, "parent"), {}, Feature("parent", (), False)),
    _native("add_dependency", ("child", "producer"), {**PLACE, "evidence": ("e1",)}, RECORD,
            "add_dependency", (STORE, "child", "producer"), {**WHO, "evidence": ("e1",)}, RECORD),
    _native("cleanup_pending", (), {"store": Path(STORE)}, [{"id": "child", "group": "lib", "error": "busy"}],
            "cleanup_pending", (STORE,), {}, (PendingCleanup("child", "lib", "busy"),)),
    _native("cleanup_resolved", ("child",), {**PLACE, "evidence": ("e1",)}, RECORD,
            "cleanup_resolved", (STORE, "child"), {**WHO, "evidence": ("e1",)}, RECORD),
    _native("report_join", ("child",), {**PLACE, "revision": "r1"}, RECORD,
            "join", (STORE, "child"), {"revision": "r1", "set": None, **WHO, "evidence": ()}, RECORD),
    _native("report_join", ("child",), {**PLACE, "revision": "r1", "set": "batch"}, RECORD,
            "join", (STORE, "child"), {"revision": "r1", "set": "batch", **WHO, "evidence": ()}, RECORD),
    _native("report_zone_test", ("child",), {**PLACE, "revision": "r1"}, RECORD,
            "zone_test_pass", (STORE, "child"), {"revision": "r1", "outcome": "passed", **WHO, "evidence": ()},
            RECORD),
    _native("report_push_verified", ("child",), {**PLACE, "pushed": "r1", "remote": "origin"}, RECORD,
            "push_verified", (STORE, "child"), {"pushed": "r1", "remote": "origin", **WHO, "evidence": ()}, RECORD),
])
def test_native_route(method, args, kwargs, answer, call, expected):
    mixed, native, cli = _mixed(answer=answer)
    assert getattr(mixed, method)(*args, **kwargs) == expected
    sent = [(name, words, {key: json.loads(value) if key.endswith("_json") else value
                           for key, value in options.items()}) for name, words, options in native.calls]
    assert sent == [call]
    assert cli == []


def _shown(record):
    return {"show": (0, {"ok": True, "record": record})}


UNNAMED = (3, {"ok": False, "rule": "store-not-named"})
PROOF = [PolicyResult(ident, name, "pass", "r1", "lib", AT, "dan", ("proof",)).to_json()
         for ident, name in (("e1", "zone-test"), ("e2", "push-verified"))]
CLOSE = {**PLACE, "disposition": CloseDisposition("removed", "", ()), "evidence": ("e1", "e2")}


@pytest.mark.parametrize("method,args,kwargs,answers,verbs,expected,fault", [
    pytest.param("record_result", ("child", RESULT), {}, {"result": UNNAMED}, ["result"], None,
                 "store-not-named", id="record-omitted-store"),
    pytest.param("evaluate", ASK, {"order": "child"}, {"evaluate": UNNAMED}, ["evaluate"], None,
                 "store-not-named", id="ordered-evaluate-omitted-store"),
    pytest.param("stored_results", ("child",), READ, _shown({"results": []}), ["show"], StoredResults("empty"), None,
                 id="stored-results"),
    pytest.param("order", ("child",), READ, _shown({"id": "child", "group": "lib", "goal": "ship",
                 "done_when": "done"}), ["show"], OrderIdentity("child", "lib", None, "ship", "done", None, ()), None,
                 id="order"),
    pytest.param("order_state", ("child",), READ, _shown({"state": "cut"}), ["show"], "open", None, id="order-state"),
    pytest.param("close_evidence", ("child",), READ,
                 _shown({"history": [{"event": {"step": {"close": {}}}, "evidence": ["e1", "e2"]}]}), ["show"],
                 ("e1", "e2"), None, id="close-evidence"),
    pytest.param("lifecycle_facts", ("child",), READ,
                 _shown({"history": [{"event": {"step": {"join": {"revision": "r1"}}}}]}), ["show"],
                 (LifecycleFact(kind="join", revision="r1"),), None, id="lifecycle-facts"),
    pytest.param("close", ("child",), CLOSE, {**_shown({"results": PROOF}), "close": (0, {"ok": True,
                 "record": RECORD})}, ["show", "close"], RECORD, None, id="close"),
    pytest.param("close", ("child",), CLOSE, {**_shown({"results": PROOF}), "close": (3, {"ok": False,
                 "rule": "transition-not-allowed"})}, ["show", "close"], None, "transition-not-allowed",
                 id="close-write-refused-once"),
    pytest.param("order", ("child",), READ, {"show": (5, {"ok": False, "error": "io"})}, ["show"], None, "io",
                 id="read-error-once"),
])
def test_cli_route(method, args, kwargs, answers, verbs, expected, fault):
    mixed, native, cli = _mixed(answers)
    if fault:
        with pytest.raises(PolicyFault) as error:
            getattr(mixed, method)(*args, **kwargs)
        assert error.value.outcome == fault
    else:
        assert getattr(mixed, method)(*args, **kwargs) == expected
    assert [argv[1] for argv in cli] == verbs
    assert all("child" in argv and ("--store" in argv) == ("store" in kwargs) for argv in cli)
    assert native.calls == []


@pytest.mark.parametrize("method,args,kwargs,error,outcome,sent", [
    pytest.param("cut", ("child",), {**CUT, "group": None, "parent": "feature"}, None, "group-required", [],
                 id="groupless-child"),
    pytest.param("cut", ("child",), CUT, Native.RuleError("no", rule="id-clash"), "id-clash", ["cut"], id="cut"),
    pytest.param("record_result", ("child", RESULT), READ, Native.StoreError("no", kind="io"), "exit 5",
                 ["record_result"], id="record-store"),
    pytest.param("record_result", ("child", RESULT), READ, Native.NotFoundError("no"), "exit 4",
                 ["record_result"], id="record-not-found"),
    pytest.param("evaluate", ASK, {}, Native.RuleError("no", rule="bad-policy"), "bad-policy", ["evaluate"],
                 id="evaluate"),
    pytest.param("feature", ("parent",), READ, Native.StoreError("no", kind="torn"), "torn", ["feature"],
                 id="feature-read"),
    pytest.param("cleanup_pending", (), READ, Native.StoreError("no", kind="access"), "access",
                 ["cleanup_pending"], id="pending-read"),
    pytest.param("add_dependency", ("child", "producer"), PLACE, Native.RuleError("no", rule="cycle"), "cycle",
                 ["add_dependency"], id="add-dependency"),
    pytest.param("cleanup_resolved", ("child",), PLACE, Native.NotFoundError("no"), "exit 4",
                 ["cleanup_resolved"], id="cleanup-resolved"),
    pytest.param("report_join", ("child",), {**PLACE, "revision": "r1"},
                 Native.RuleError("no", rule="transition-not-allowed"), "transition-not-allowed", ["join"], id="join"),
    pytest.param("report_zone_test", ("child",), {**PLACE, "revision": "r1"}, Native.UsageError("no"), "exit 2",
                 ["zone_test_pass"], id="zone-test"),
    pytest.param("report_push_verified", ("child",), {**PLACE, "pushed": "r1", "remote": "origin"},
                 Native.StoreError("no", kind="io"), "io", ["push_verified"], id="push-verified"),
])
def test_native_fault(method, args, kwargs, error, outcome, sent):
    mixed, native, cli = _mixed(error=error)
    with pytest.raises(PolicyFault) as fault:
        getattr(mixed, method)(*args, **kwargs)
    assert fault.value.outcome == outcome
    assert [name for name, _, _ in native.calls] == sent
    assert cli == []


def test_correction_asks_one_route():
    answer = {"ok": True, "number": 2, "successor": "part-02", "disposition": "issue", "replay": False}
    mixed, native, cli = _mixed({"correction": (0, answer)}, answer=answer)
    result = mixed.correction(CorrectionInput("part", "submission-1", "part-01", "rev-1", 2, ()))
    assert result == CorrectionResult(2, "part-02", "issue", False)
    assert [argv[1] for argv in cli] == ["correction"]
    assert native.calls == []
