import json
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import pytest

from dan.adapters.ccwko_lib import CcwkoLib


_STORE = "fixture-store"
_AT = "2026-01-02T03:04:05Z"
_ACTOR = "lead"
_EVIDENCE = ("proof-one", "proof-two")
_REPORT = {"at": _AT, "actor": _ACTOR, "evidence": _EVIDENCE}


class PolicyFault(Exception):
    def __init__(self, outcome, detail=""):
        super().__init__(outcome)
        self.outcome = outcome
        self.detail = detail


def _adapter(native):
    return CcwkoLib(native, feature_from_answer=lambda answer: ("feature", answer),
                     pending_from_answer=lambda answer: ("pending", answer),
                     evaluation_from_answer=lambda answer: ("evaluation", answer), fault=PolicyFault)


def _dispatch(name, args, kwargs, native_args, native_kwargs, answer, expected):
    native = Mock()
    getattr(native, name).return_value = answer
    assert getattr(_adapter(native), name)(*args, **kwargs) == expected
    assert native.mock_calls == [getattr(call, name)(*native_args, **native_kwargs)]


def test_open_orders():
    rows = [{"record": {"id": "child", "state": "cut"}, "gaps": ["src"]}]
    _dispatch("open_orders", (), {"store": _STORE}, (_STORE,), {}, rows,
              [{"record": {"id": "child", "state": "cut"}, "gaps": ["src"]}])


@pytest.mark.parametrize("order,store,state,supply_store", [
    pytest.param("child", _STORE, "closed", True, id="ordered"),
    pytest.param(None, None, None, False, id="optional-store-omitted"),
    pytest.param(None, None, None, True, id="optional-store-none"),
])
def test_evaluate(order, store, state, supply_store):
    policy = {"transitions": {"zone": {"default": ["zone-test"]}}}
    results = [{"id": "result-1", "name": "zone-test", "outcome": "pass", "revision": "rev",
                "scope": "shared", "at": _AT, "actor": _ACTOR, "evidence": ["proof-one"]}]
    answer = {"eligible": False, "requirements": [], "missing": ["zone-test"],
              "failed": [], "held": [], "stale": []}
    if state is not None:
        answer["state"] = state
    native = Mock()
    native.evaluate.return_value = answer
    result = _adapter(native).evaluate("zone", "parent", "rev", "shared", policy, results,
                                      revisions={"zone-test": "rev"},
                                      **({"order": order} if order else {}),
                                      **({"store": store} if supply_store else {}))
    assert result == ("evaluation", {"eligible": False, "requirements": [], "missing": ["zone-test"],
                                      "failed": [], "held": [], "stale": [],
                                      **({"state": "closed"} if order else {})})
    assert native.evaluate.call_count == 1
    native_args, native_kwargs = native.evaluate.call_args
    assert native.mock_calls == [call.evaluate(*native_args, **native_kwargs)]
    assert native_args == ()
    assert json.loads(native_kwargs.pop("policy_json")) == policy
    assert json.loads(native_kwargs.pop("results_json")) == results
    assert native_kwargs == {"transition": "zone", "parent": "parent", "revision": "rev", "scope": "shared",
                             "revision_of": {"zone-test": "rev"}, "order": order, "store": store}


@pytest.mark.parametrize("store_kwargs", [
    pytest.param({}, id="omitted"),
    pytest.param({"store": None}, id="none"),
])
def test_evaluate_order_without_store(store_kwargs):
    native = Mock()
    with patch("builtins.open", side_effect=AssertionError("store access")), \
         patch("pathlib.Path.open", side_effect=AssertionError("store access")), \
         patch("os.open", side_effect=AssertionError("store access")):
        with pytest.raises(PolicyFault) as caught:
            _adapter(native).evaluate("zone", "parent", "rev", "shared",
                                      {"transitions": {"zone": {"default": ["zone-test"]}}}, [], order="child",
                                      **store_kwargs)
    assert caught.value.outcome == "exit 2"
    assert native.mock_calls == []


def test_record_result():
    result = SimpleNamespace(id="result-2", name="zone-test", outcome="pass", revision="rev",
                             scope="shared", at=_AT, actor=_ACTOR, evidence=_EVIDENCE,
                             supersedes="result-1")
    native_kwargs = {"result_id": "result-2", "name": "zone-test", "outcome": "pass",
                     "revision": "rev", "scope": "shared", **_REPORT, "supersedes": "result-1"}
    _dispatch("record_result", ("child", result), {"store": _STORE}, (_STORE, "child"), native_kwargs,
              {"id": "child", "results": [{"id": "result-2"}]}, None)


@pytest.mark.parametrize("method,args,kwargs", [
    pytest.param("record_result", ("child", SimpleNamespace(
        id="r", name="zone-test", outcome="pass", revision="rev", scope="shared", at=_AT,
        actor=_ACTOR, evidence=_EVIDENCE, supersedes=None)), {}, id="record-result-omitted"),
    pytest.param("record_result", ("child", object()), {"store": None}, id="record-result-none"),
    pytest.param("open_orders", (), {"store": None}, id="open-orders-none"),
    pytest.param("cut", ("child",), {"store": None, "group": "shared", "goal": "goal",
                                    "done_when": "done", **_REPORT}, id="cut-none"),
    pytest.param("join", ("child",), {"store": None, "revision": "rev", **_REPORT}, id="join-none"),
    pytest.param("zone_test_pass", ("child",), {"store": None, "revision": "rev", **_REPORT},
                 id="zone-test-pass-none"),
    pytest.param("push_verified", ("child",), {"store": None, "pushed": "rev", "remote": "rev", **_REPORT},
                 id="push-verified-none"),
    pytest.param("close", ("child",), {"store": None, "removed": True, **_REPORT}, id="close-none"),
    pytest.param("cleanup_pending", (), {"store": None}, id="cleanup-pending-none"),
    pytest.param("cleanup_resolved", ("child",), {"store": None, **_REPORT}, id="cleanup-resolved-none"),
    pytest.param("show", ("child",), {"store": None}, id="show-none"),
    pytest.param("feature", ("parent",), {"store": None}, id="feature-none"),
    pytest.param("add_dependency", ("consumer", "producer"), {"store": None, **_REPORT},
                 id="add-dependency-none"),
])
def test_record_result_without_store(method, args, kwargs):
    native = Mock()
    with patch("builtins.open", side_effect=AssertionError("store access")), \
         patch("pathlib.Path.open", side_effect=AssertionError("store access")), \
         patch("os.open", side_effect=AssertionError("store access")):
        with pytest.raises(PolicyFault) as caught:
            getattr(_adapter(native), method)(*args, **kwargs)
    assert caught.value.outcome == "exit 2"
    assert native.mock_calls == []


@pytest.mark.parametrize("disposition", [{"removed": True}, {"kept": ("folder",)}, {"clean_failed": "busy"}])
def test_close(disposition):
    kwargs = {**_REPORT, **disposition}
    _dispatch("close", ("child",), {**kwargs, "store": _STORE}, (_STORE, "child"), kwargs,
              {"id": "child", "state": "closed"}, {"id": "child", "state": "closed"})


def test_cleanup_pending():
    rows = [{"id": "child", "group": "shared", "error": "busy"}]
    _dispatch("cleanup_pending", (), {"store": _STORE}, (_STORE,), {}, rows,
              ("pending", {"pending": [{"id": "child", "group": "shared", "error": "busy"}]}))


def test_cleanup_resolved():
    _dispatch("cleanup_resolved", ("child",), {**_REPORT, "store": _STORE}, (_STORE, "child"), _REPORT,
              {"id": "child", "state": "closed"}, {"id": "child", "state": "closed"})


@pytest.mark.parametrize("group,metadata,forwarded", [
    pytest.param("shared", {}, {"attempt_of": None, "declared_paths": (), "partners": None, "folder": None},
                 id="defaults"),
    pytest.param(None, {"attempt_of": "previous", "declared_paths": ("src/", "tests/"),
                        "partners": ({"group": "other", "folder": None},), "folder": "work/child"},
                 {"attempt_of": "previous", "declared_paths": ("src/", "tests/"),
                  "partners": ({"group": "other", "folder": None},), "folder": "work/child"},
                 id="metadata-nullable-group"),
])
def test_cut(group, metadata, forwarded):
    kwargs = {"group": group, "goal": "goal", "done_when": "done", "parent": "parent",
              "depends_on": ("producer",), **_REPORT, **metadata}
    native_kwargs = {"group": group, "goal": "goal", "done_when": "done", "parent": "parent",
                     "dependencies": ("producer",), **_REPORT, **forwarded}
    _dispatch("cut", ("child",), {**kwargs, "store": _STORE}, (_STORE, "child"), native_kwargs,
              {"id": "child", "dependencies": ["producer"]}, {"id": "child", "dependencies": ["producer"]})


def test_join():
    kwargs = {"revision": "rev", "set": "batch", **_REPORT}
    _dispatch("join", ("child",), {**kwargs, "store": _STORE}, (_STORE, "child"), kwargs,
              {"id": "child", "state": "joined"}, {"id": "child", "state": "joined"})


def test_zone_test_pass():
    kwargs = {"revision": "rev", "outcome": "passed", **_REPORT}
    _dispatch("zone_test_pass", ("child",), {**kwargs, "store": _STORE}, (_STORE, "child"), kwargs,
              {"id": "child", "state": "zone_tested"}, {"id": "child", "state": "zone_tested"})


def test_push_verified():
    kwargs = {"pushed": "rev", "remote": "rev", **_REPORT}
    _dispatch("push_verified", ("child",), {**kwargs, "store": _STORE}, (_STORE, "child"), kwargs,
              {"id": "child", "state": "pushed"}, {"id": "child", "state": "pushed"})


@pytest.mark.parametrize("state", ["cut", "closed"])
def test_show(state):
    _dispatch("show", ("child",), {"store": _STORE}, (_STORE, "child"), {},
              {"id": "child", "state": state}, {"id": "child", "state": state})


def test_feature():
    answer = {"parent": "parent", "children": [], "parent_ready": False}
    _dispatch("feature", ("parent",), {"store": _STORE}, (_STORE, "parent"), {}, answer,
              ("feature", {"parent": "parent", "children": [], "parent_ready": False}))


def test_add_dependency():
    _dispatch("add_dependency", ("consumer", "producer"), {**_REPORT, "store": _STORE},
              (_STORE, "consumer", "producer"), _REPORT, {"id": "consumer", "dependencies": ["producer"]},
              {"id": "consumer", "dependencies": ["producer"]})


def test_correction():
    payload = '{"root":"0001343-b","submission_id":"s1","attempt_of":null,"revision":"r1","threshold":4,"history":[]}'
    _dispatch("correction", (payload,), {}, (payload,), {},
              {"number": 1, "successor": "0001343-b-01", "disposition": "issue", "replay": False},
              {"number": 1, "successor": "0001343-b-01", "disposition": "issue", "replay": False})


@pytest.mark.parametrize("name,attribute,value,outcome,promotion", [
    ("RuleError", "rule", "already-joined", "already-joined", False),
    ("NotFoundError", None, None, "exit 4", False),
    ("UsageError", None, None, "exit 2", False),
    ("StoreError", "kind", "torn", "torn", False),
    ("StoreError", "kind", "access", "access", False),
    ("StoreError", "kind", "io", "io", False),
    ("RuleError", "rule", "bad-policy", "bad-policy", True),
    ("UsageError", None, None, "exit 2", True),
    ("NotFoundError", None, None, "exit 4", True),
    ("StoreError", "kind", "torn", "exit 5", True),
    ("StoreError", "kind", "access", "exit 5", True),
    ("StoreError", "kind", "io", "exit 5", True),
])
def test_native_error_translation(name, attribute, value, outcome, promotion):
    native = Mock()
    for error_name, parent in (("RuleError", ValueError), ("NotFoundError", LookupError),
                               ("UsageError", ValueError), ("StoreError", OSError)):
        setattr(native, error_name, type(error_name, (parent,), {}))
    error = getattr(native, name)("specific reason")
    error.reason = "specific reason"
    if attribute:
        setattr(error, attribute, value)
    method = "record_result" if promotion else "close"
    getattr(native, method).side_effect = error
    adapter = _adapter(native)
    with pytest.raises(PolicyFault) as caught:
        if promotion:
            result = SimpleNamespace(id="r", name="zone-test", outcome="pass", revision="rev",
                                     scope="shared", at=_AT, actor=_ACTOR, evidence=_EVIDENCE,
                                     supersedes=None)
            adapter.record_result("child", result, store=_STORE)
        else:
            adapter.close("child", store=_STORE, **({} if name == "UsageError" else {"removed": True}), **_REPORT)
    assert caught.value.outcome == outcome
    assert caught.value.detail == "specific reason"
    assert caught.value.__cause__ is error
    if promotion and attribute == "kind":
        assert caught.value.__cause__.kind == value
    assert len(native.mock_calls) == 1
    assert native.mock_calls[0][0] == method
    if name == "UsageError" and not promotion:
        args, kwargs = native.close.call_args
        assert args == (_STORE, "child")
        assert not kwargs.get("removed")
        assert not kwargs.get("kept")
        assert kwargs.get("clean_failed") is None
