# codechi:test rit
import json
from pathlib import Path

import pytest

from dan.contracts.cut_replay_cases import CUT_REPLAY_CASES
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult


@pytest.mark.parametrize("record_as_path", [False, True], ids=["record-str-evaluate-path", "record-path-evaluate-str"])
def test_evaluate(promotion_policy, promotion_case, tmp_path, record_as_path):
    policy, lifecycle = promotion_policy
    store = tmp_path / "store"
    case = promotion_case
    if lifecycle is None and not any(step["operation"] in ("result", "evaluate") for step in case["request"]):
        pytest.skip("lifecycle-only fixture has no promotion operation")
    for step, expected in zip(case["request"], case["expected"], strict=True):
        operation = step["operation"]
        if operation == "result":
            result = PolicyResult(step["result_id"], step["name"], step["outcome"], step["revision"], step["scope"],
                                  step["at"], step["actor"], tuple(step["evidence"]), step.get("supersedes"))
            result_store = store / "missing" if step.get("missing_store") else store
            result_store = result_store if record_as_path else str(result_store)
            if "rule" in expected:
                with pytest.raises(PolicyFault) as error:
                    policy.record_result(step["id"], result, store=result_store)
                assert error.value.outcome == expected["rule"]
            else:
                assert policy.record_result(step["id"], result, store=result_store) is None
                if lifecycle is not None:
                    lifecycle(step, expected)
                if case["name"] == "dan_result_then_evaluate_with_producer_revisions":
                    cut = case["request"][0]
                    other = tmp_path / "other-store"
                    policy.cut(cut["id"], store=other, group=cut["group"], goal=cut["goal"],
                               done_when=cut["done_when"], at=cut["at"], actor=cut["actor"])
                    assert policy.record_result(step["id"], result, store=other if record_as_path else str(other)) is None
            continue
        if operation != "evaluate":
            if lifecycle is not None:
                lifecycle(step, expected)
            continue
        args = (step["transition"], step["parent"], step["revision"], step["scope"],
                step.get("policy", case["policy"]), [*case["results"], *step.get("results", [])])
        kwargs = {"revisions": step.get("revision_of", {}), "order": step.get("order"),
                  "store": str(store) if record_as_path else store}
        if "rule" in expected:
            with pytest.raises(PolicyFault) as error:
                policy.evaluate(*args, **kwargs)
            assert error.value.outcome == expected["rule"]
            if "reason_contains" in expected:
                assert expected["reason_contains"] in error.value.detail
            continue
        answer = expected["answer"]
        result = policy.evaluate(*args, **kwargs)
        assert result.eligible is answer["eligible"]
        assert result.state == answer.get("state")
        assert result.requirements == tuple(item["requirement"] for item in answer["requirements"])
        assert result.missing == tuple(answer["missing"])
        assert result.failed == tuple(answer["failed"])
        assert result.held == tuple(answer["held"])
        assert result.stale == tuple(answer["stale"])
        assert result.reasons == tuple(tuple(item["alternatives"]) for item in answer["requirements"])
        if case["name"] == "dan_result_then_evaluate_with_producer_revisions":
            other = tmp_path / "other-store"
            kwargs["store"] = str(other) if record_as_path else other
            assert policy.evaluate(*args, **kwargs) == result


@pytest.mark.parametrize("promotion_case", ["correction-issue", "correction-refer", "correction-replay",
                                            "correction-revision-refusal", "correction-feature-part",
                                            "correction-three-digits"], indirect=True)
def test_correction(promotion_policy, promotion_case):
    from dan.model.correction_input import CorrectionInput
    from dan.model.rejection import Rejection

    policy, check_invocation = promotion_policy
    for step, expected in zip(promotion_case["request"], promotion_case["expected"], strict=True):
        value = step["input"]
        history = tuple(Rejection(value["root"], item["submission_id"], item["revision"], tuple(item["evidence"]),
                                  item["at"], number=item.get("number"), disposition=item.get("disposition"))
                        for item in value["history"])
        request = CorrectionInput(value["root"], value["submission_id"], value["attempt_of"], value["revision"],
                                  value["threshold"], history)
        if "rule" in expected:
            with pytest.raises(PolicyFault) as refusal:
                policy.correction(request)
            assert refusal.value.outcome == expected["rule"], expected.get("spec")
        else:
            result = policy.correction(request)
            answer = expected["answer"]
            assert (result.number, result.successor, result.disposition, result.replay) == (
                answer["number"], answer["successor"], answer["disposition"], answer["replay"])
        if check_invocation is not None:
            check_invocation(value, expected)


@pytest.mark.parametrize("promotion_case", ["empty", "unmet", "producer-closed", "closed", "withdrawn",
                                            "closed-and-withdrawn", "only-withdrawn"], indirect=True)
def test_feature(promotion_policy, promotion_case, tmp_path):
    from dan.model.feature import Feature
    from dan.model.feature_child import FeatureChild

    policy, _ = promotion_policy
    name, _, children, ready = promotion_case
    answer = policy.feature(f"parent-{name}", store=tmp_path / "store")
    assert isinstance(answer, Feature)
    assert answer.parent == f"parent-{name}"
    assert answer.parent_ready is ready
    assert answer.children == tuple(FeatureChild(
        id=child["id"], group=child["group"], state=child["state"],
        dependencies=tuple(child["dependencies"]), unmet_dependencies=tuple(child["unmet_dependencies"]),
        cleanup_pending=child["cleanup_pending"]) for child in children)


@pytest.mark.parametrize("promotion_case", ["stored-results"], indirect=True)
@pytest.mark.parametrize("order,state,folder", [
    pytest.param("results-order", "results", "store", id="full-payload"),
    pytest.param("empty-order", "empty", "store", id="existing-empty-order"),
    pytest.param("absent-order", "absent-order", "store", id="absent-order"),
    pytest.param("absent-order", "absent-order", "empty-store", id="existing-empty-store"),
    pytest.param("results-order", "missing-store", "missing-store", id="missing-store"),
])
def test_stored_results(promotion_policy, promotion_case, tmp_path, order, state, folder):
    from dataclasses import FrozenInstanceError

    policy, case = promotion_policy
    store = tmp_path / "store"
    store.mkdir()
    for step in case["request"]:
        if step["operation"] == "cut":
            policy.cut(step["id"], store=store, group=step["group"], goal=step["goal"],
                       done_when=step["done_when"], at=step["at"], actor=step["actor"])
        else:
            policy.record_result(step["id"], PolicyResult(
                step["result_id"], step["name"], step["outcome"], step["revision"], step["scope"],
                step["at"], step["actor"], tuple(step["evidence"]), step.get("supersedes")), store=store)
    target = tmp_path / folder
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    answer = policy.stored_results(order, store=target)
    from dan.model.stored_results import StoredResults

    assert isinstance(answer, StoredResults)
    assert answer.state == state
    assert answer.results == ((
        PolicyResult("z-first", "zone-test", "held", "r1", "lib", "2026-12-26T10:00:00Z", "dan",
                     ("z-proof", "a-proof")),
        PolicyResult("a-second", "zone-test", "fail", "r2", "lib", "2026-12-26T11:00:00Z", "reviewer",
                     ("second-proof",), "z-first"),
    ) if state == "results" else ())
    assert bool(answer.detail) == (state in ("absent-order", "missing-store"))
    with pytest.raises(FrozenInstanceError):
        answer.state = "empty"
    assert {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()} == before
    if state == "missing-store":
        assert not target.exists()


@pytest.mark.parametrize("promotion_case", [
    "order-state-open-root", "order-state-open-parent", "order-state-closed-root", "order-state-closed-parent",
    "order-state-withdrawn-root", "order-state-withdrawn-parent", "order-state-absent-root", "order-state-absent-parent",
    "order-state-missing-root", "order-state-unknown-root",
], indirect=True)
def test_order_state(promotion_policy, promotion_case, tmp_path):
    policy, seed = promotion_policy
    raw = seed()
    expected = promotion_case["state"]
    if expected in ("missing", "unknown"):
        with pytest.raises(PolicyFault) as error:
            policy.order_state("state-child", store=tmp_path / "store")
        assert error.value.outcome == "unreadable-json"
        return
    assert policy.order_state("state-child", store=tmp_path / "store") == expected, f"raw record: {raw!r}"


@pytest.mark.parametrize("promotion_case", [
    "close-evidence-closed", "close-evidence-absent", "close-evidence-open",
], indirect=True)
def test_close_evidence(promotion_policy, promotion_case, tmp_path):
    policy, seed = promotion_policy
    seed()
    if promotion_case["state"] == "closed":
        assert policy.close_evidence("state-child", store=tmp_path / "store") == ("zone", "push")
    else:
        with pytest.raises(PolicyFault) as error:
            policy.close_evidence("state-child", store=tmp_path / "store")
        assert error.value.outcome == {"absent": "absent", "open": "no-close"}[promotion_case["state"]]


@pytest.mark.parametrize("promotion_case", CUT_REPLAY_CASES, indirect=True, ids=lambda case: case["name"])
def test_order(promotion_policy, promotion_case, tmp_path):
    from dan.model.order_identity import OrderIdentity

    policy, wire = promotion_policy
    store = tmp_path / "store"
    if "invalid_cut" in promotion_case:
        cut = promotion_case["invalid_cut"]
        with pytest.raises(PolicyFault) as error:
            policy.cut(cut["id"], store=store, group=cut["group"], goal=cut["goal"],
                       done_when=cut["done_when"], at=cut["at"], actor=cut["actor"], parent=cut["parent"])
        assert error.value.outcome == "group-required"
        return
    cut, read = promotion_case["request"]
    args = dict(store=store, group=cut["group"], goal=cut["goal"], done_when=cut["done_when"],
                at=cut["at"], actor=cut["actor"], parent=cut.get("parent"),
                depends_on=tuple(cut.get("depends_on", ())))
    record = policy.cut(cut["id"], **args)
    assert record["id"] == cut["id"]
    if promotion_case.get("repeat"):
        with pytest.raises(PolicyFault) as error:
            policy.cut(cut["id"], **args)
        assert error.value.outcome == "record-exists"
        if wire is not None:
            assert wire.result.returncode == 3
    expected = promotion_case["expected"][1]["record"]
    actual = policy.order(read["id"], store=store)
    if expected is None:
        assert actual is None
        return
    if wire is not None and "pinned" in promotion_case:
        pinned = promotion_case["pinned"]
        revision = Path(wire.argv[0]).with_name("revision")
        if revision.is_file() and revision.read_text().startswith(pinned["revision"]):
            for raw in (record, json.loads(wire.result.stdout)["record"]):
                assert {name: raw[name] for name in pinned["record"]} == pinned["record"]
    assert actual == OrderIdentity(order=expected["id"], group=expected["group"], parent=expected["parent"],
                                   goal=expected["goal"], done_when=expected["done_when"],
                                   attempt_of=expected["attempt_of"], dependencies=tuple(expected["dependencies"]))

@pytest.mark.parametrize("promotion_case", ["cut-new", "cut-duplicate", "cut-case-clash", "cut-successor"], indirect=True)
def test_cut(promotion_policy, promotion_case, tmp_path):
    policy, _ = promotion_policy
    case = promotion_case
    store = tmp_path / "store"
    step = case["request"][0]
    rule = case["expected"][0].get("rule")
    args = dict(store=store, parent=step["parent"], group=step["group"], goal=step["goal"],
                done_when=step["done_when"], depends_on=tuple(step["depends_on"]),
                at=step["at"], actor=step["actor"], evidence=tuple(step["evidence"]))
    if "attempt_of" in step:
        args["attempt_of"] = step["attempt_of"]
    if rule:
        with pytest.raises(PolicyFault) as error:
            policy.cut(step["id"], **args)
        assert error.value.outcome == rule
        return
    record = policy.cut(step["id"], **args)
    assert record["id"] == step["id"] and record["state"] == "cut"
    feature = policy.feature(step["parent"], store=store)
    if "attempt_of" in step:
        assert tuple(child.id for child in feature.children) == (step["attempt_of"], step["id"])
        assert feature.children[1].attempt_of == step["attempt_of"]
    else:
        assert tuple(child.id for child in feature.children) == (step["depends_on"][0], step["id"])
        assert feature.children[1].dependencies == (step["depends_on"][0],)
        assert feature.children[1].unmet_dependencies == (step["depends_on"][0],)


@pytest.mark.parametrize("promotion_case", ["admission-not-closed"], indirect=True)
def test_cut_admission(promotion_policy, promotion_case, tmp_path):
    policy, _ = promotion_policy
    step = promotion_case["request"][0]
    args = dict(store=tmp_path / "store", parent=step["parent"], group=step["group"], goal=step["goal"],
                done_when=step["done_when"], at=step["at"], actor=step["actor"], evidence=tuple(step["evidence"]))
    if "attempt_of" in step:
        args["attempt_of"] = step["attempt_of"]
    with pytest.raises(PolicyFault) as error:
        policy.cut(step["id"], **args)
    expected = promotion_case["expected"][0]
    assert error.value.outcome == expected["rule"], expected.get("spec")
    if "exit_code" in expected:
        assert policy.proc.result.returncode == expected["exit_code"], expected["spec"]


@pytest.mark.parametrize("promotion_case", ["edge-cut-new", "edge-closed-repeat", "edge-withdrawn-repeat",
                                            "edge-closed-new", "edge-withdrawn-new"], indirect=True)
def test_add_dependency(promotion_policy, promotion_case, tmp_path):
    policy, snapshot = promotion_policy
    case = promotion_case
    store = tmp_path / "store"
    step = case["request"][0]
    rule = case["expected"][0].get("rule")
    args = dict(store=store, at=step["at"], actor=step["actor"], evidence=tuple(step["evidence"]))
    before = snapshot()
    if rule:
        with pytest.raises(PolicyFault) as error:
            policy.add_dependency(step["id"], step["depends_on"], **args)
        assert error.value.outcome == "transition-not-allowed"
        return
    record = policy.add_dependency(step["id"], step["depends_on"], **args)
    assert record["state"] == case["seed"][-1][0]
    assert "seed-evidence" in json.dumps(record["history"])
    if case["name"].endswith("repeat") and before is not None:
        assert before == snapshot()
    before = snapshot()
    assert policy.add_dependency(step["id"], step["depends_on"], **args) == record
    if before is not None:
        assert before == snapshot()
    feature = policy.feature(f"parent-{case['name']}", store=store)
    child = next(child for child in feature.children if child.id == step["id"])
    assert child.dependencies == (step["depends_on"],)
    assert child.unmet_dependencies == (step["depends_on"],)
    assert child.state == case["seed"][-1][0]


@pytest.mark.parametrize("promotion_case", [
    "close-valid", "close-missing", "close-zone-fail", "close-push-fail", "close-held", "close-wrong-kind",
    "close-revision", "close-superseded", "close-failure", "close-removed", "close-kept",
], indirect=True)
def test_close(promotion_policy, promotion_case, tmp_path):
    import inspect

    policy, snapshot = promotion_policy
    parameters = inspect.signature(policy.close).parameters
    assert "disposition" in parameters
    assert parameters["disposition"].kind is inspect.Parameter.KEYWORD_ONLY
    assert parameters["disposition"].default is inspect.Parameter.empty
    assert not {"removed", "kept", "clean_failed"} & parameters.keys()
    from dan.model.close_disposition import CloseDisposition

    case = promotion_case
    store = tmp_path / "store"
    step = next(step for step in case["request"] if step["operation"] == "close")
    disposition = CloseDisposition("kept" if "kept" in step else step.get("removal", "clean-failed"),
                                   step.get("clean_failed", ""), tuple(step.get("kept", ())))
    args = dict(store=store, disposition=disposition, at=step["at"], actor=step["actor"],
                evidence=tuple(step["evidence"]))
    if case["close_refusal"]:
        before = snapshot()
        with pytest.raises(PolicyFault) as error:
            policy.close(step["id"], **args)
        assert error.value.outcome == case["close_refusal"]
        if before is not None:
            assert snapshot() == before
        feature = policy.feature(f"parent-{case['name']}", store=store)
        assert feature.children[0].state == "pushed"
    else:
        record = policy.close(step["id"], **args)
        assert record["state"] == "closed"
        removals = {"close-removed": "removed", "close-kept": {"kept": ["local.txt", "scratch.db"]}}
        if case["name"] in removals:
            assert record["history"][-1]["event"]["step"]["close"]["removal"] == removals[case["name"]]
        if case["name"] == "close-failure":
            feature = policy.feature(f"parent-{case['name']}", store=store)
            assert feature.children[0].cleanup_pending is True


@pytest.mark.parametrize("promotion_case", ["pending-cleanup"], indirect=True)
def test_cleanup_pending(promotion_policy, promotion_case, tmp_path):
    from dan.model.close_disposition import CloseDisposition
    from dan.model.pending_cleanup import PendingCleanup

    policy, _ = promotion_policy
    store = tmp_path / "store"
    step = next(step for step in promotion_case["request"] if step["operation"] == "close")
    policy.close(step["id"], store=store, disposition=CloseDisposition("clean-failed", "busy"), at=step["at"],
                 actor=step["actor"], evidence=tuple(step["evidence"]))
    assert policy.cleanup_pending(store=store) == (PendingCleanup(id=step["id"], group=step["id"].lower(), error="busy"),)


@pytest.mark.parametrize("promotion_case", ["resolve-cleanup"], indirect=True)
def test_cleanup_resolved(promotion_policy, promotion_case, tmp_path):
    from dan.model.close_disposition import CloseDisposition

    policy, _ = promotion_policy
    store = tmp_path / "store"
    close = next(step for step in promotion_case["request"] if step["operation"] == "close")
    resolved = next(step for step in promotion_case["request"] if step["operation"] == "cleanup-resolved")
    policy.close(close["id"], store=store, disposition=CloseDisposition("clean-failed", "busy"), at=close["at"],
                 actor=close["actor"], evidence=tuple(close["evidence"]))
    assert len(policy.cleanup_pending(store=store)) == 1
    args = dict(store=store, at=resolved["at"], actor=resolved["actor"], evidence=tuple(resolved["evidence"]))
    record = policy.cleanup_resolved(resolved["id"], **args)
    assert record["state"] == "closed"
    assert policy.cleanup_pending(store=store) == ()
    assert policy.cleanup_resolved(resolved["id"], **args) == record
