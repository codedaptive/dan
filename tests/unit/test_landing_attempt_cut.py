import json
from argparse import Namespace
from contextlib import nullcontext
from dataclasses import dataclass, fields, replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.wo_trees.cut import cmd_wo_cut
from dan.model.errors import JjError
from dan.model.feature import Feature
from dan.model.feature_child import FeatureChild
from dan.model.policy_fault import PolicyFault
from dan.model.policy_result import PolicyResult
from dan.model.process import Result


@dataclass(frozen=True)
class _OrderIdentity:
    order: str
    group: str
    parent: str | None
    goal: str
    done_when: str
    attempt_of: str | None
    dependencies: tuple[str, ...]

    def differences(self, other):
        return tuple(field.name for field in fields(self) if getattr(self, field.name) != getattr(other, field.name))


@pytest.fixture
def attempt_case(landing_case):
    ports, team = landing_case
    team.m["land"], team.zones = {"enabled": True, "seed_index": False}, {"app": ["app"]}
    team.save_wo({"wo": "previous", "zone": "app", "goal": "Previous goal", "done": "Saved done"})
    ports.files.ensure_folder(team.repo / ".git")
    ports.files.write_text(team.dir / "ccwuji-setup.json", "{}")
    ports.proc.programs["git"] = lambda _: (0, Result(0, b"zone-tip\n"))
    ports.history.exclusive = lambda _: nullcontext()
    ports.history.file_list = lambda *_: ["app/source.py"]
    ports.history.add_zone_folder = Mock(side_effect=lambda repo, path, *args, **kwargs: ports.files.ensure_folder(path))
    ports.history.add_request_folder = Mock(side_effect=lambda repo, zone, path, *args, **kwargs: ports.files.ensure_folder(path))
    ports.history.widen_folder, ports.exclude = Mock(), Mock()
    ports.ensure_zone_branch, ports.build_dirs = lambda team, zone: "zone/" + zone, lambda _: []
    ports.actor, ports.promotion_store = "coordinator", team.root / "ccwko/store"
    ports.rejection_history = SimpleNamespace(entry_for_order=Mock(), consume=Mock())
    ports.feature_policy = SimpleNamespace(cut=Mock(return_value={}), order=Mock(return_value=None),
                                           order_state=Mock(return_value="closed"),
                                           close_evidence=Mock(return_value=("test-id", "push-id")))
    results = (
        PolicyResult("test-id", "zone-test", "pass", "verified-revision", "app", "2026-12-29T12:00:00Z",
                     "coordinator", ("receipt",)),
        PolicyResult("push-id", "push-verified", "pass", "verified-revision", "app", "2026-12-29T12:00:00Z",
                     "coordinator", ("ref=refs/heads/app", "sha=verified-revision", "zone-test-id=test-id")),
    )
    ports.promotion = SimpleNamespace(correction=Mock(),
                                      stored_results=Mock(return_value=SimpleNamespace(state="results", results=results)))
    intent = SimpleNamespace(goal="Saved goal", part="feature-part", parent=None, dependencies=())
    outcome = SimpleNamespace(number=7, successor="saved-successor", disposition="issue", replay=False)
    rejection = SimpleNamespace(order="previous", submission_id="submission-a", revision="rejected-revision",
                                evidence=("review",), at="2026-12-29T11:00:00Z")
    entry = SimpleNamespace(root="previous", submission_id="submission-a", intent=intent,
                            rejections=(rejection,), outcome=outcome, authorization=None, consumed_by=None)
    return SimpleNamespace(ports=ports, team=team, entry=entry,
                           path=team.root / "wo/app/saved-successor")


@pytest.mark.parametrize("case", ["absent", "unauthorized", "ambiguous", "issue", "authorized-refer", "replay",
    "successor-mismatch", "consumed-different", "unrelated-live", "unrelated-retired", "retired-predecessor",
    "checkout-retry", "missing-successor", "landed-predecessor", "landed-without-rejection",
    "landed-live-precedence", "landed-retired-precedence", "chained-root", "chained-contradictory-root"])
def test_cmd_wo_cut_attempt_of(attempt_case, capsys, case):
    ports, team, entry, path = attempt_case.ports, attempt_case.team, attempt_case.entry, attempt_case.path
    if case in ("absent", "ambiguous", "landed-without-rejection"):
        message = ("multiple candidates: submission-a, submission-b" if case == "ambiguous"
                   else "no rejection for previous")
        ports.rejection_history.entry_for_order.side_effect = ValueError(message)
    else:
        if case in ("unauthorized", "authorized-refer"):
            entry.outcome.disposition = "refer"
        if case == "authorized-refer":
            entry.authorization = ("designer", "2026-12-29T12:00:00Z")
        if case == "consumed-different":
            entry.consumed_by = "saved-successor"
            ports.rejection_history.entry_for_order.side_effect = ValueError("no current rejection: submission-a")
        else:
            ports.rejection_history.entry_for_order.return_value = entry
    if case.startswith("landed-"):
        team.log({"landed": "previous", "zone": "app", "done": "Landed done",
                  "commit": "zone-tip", "ref": "refs/heads/app", "sha": "zone-tip"})
        team.log({"change_id": "previous", "zone": "other", "done": "Publication done"})
        team.log({"landed": "unrelated", "zone": "other", "done": "Unrelated done",
                  "commit": "other-tip", "ref": "refs/heads/other", "sha": "other-tip"})
        if case != "landed-live-precedence":
            ports.files.remove(team.wo_file("previous"))
    retired = None
    if case in ("retired-predecessor", "landed-retired-precedence"):
        if case == "retired-predecessor":
            ports.files.remove(team.wo_file("previous"))
        retired = team.wo_file("previous").with_suffix(".retired.json")
        team.save_record(retired, {"wo": "previous", "zone": "app", "goal": "Previous goal", "done": "Saved done"})
        retired_bytes = ports.files.read_bytes(retired)
    existing = team.wo_file("saved-successor") if case in ("unrelated-live", "unrelated-retired") else None
    if existing is not None:
        if case == "unrelated-retired":
            existing = existing.with_suffix(".retired.json")
        ports.files.write_text(existing, '{"wo":"saved-successor","zone":"app","goal":"Unrelated","done":"Other"}')
    if case in ("chained-root", "chained-contradictory-root"):
        team.save_wo({**team.wo("previous"), "attempt_of": "original"})
        entry.root = "original" if case == "chained-root" else "previous"
    predecessor = _OrderIdentity("previous", "app", None, "Saved goal",
                                 "Landed done" if case in ("landed-predecessor", "landed-without-rejection")
                                 else "Saved done", "original" if case.startswith("chained-") else None, ())
    ports.feature_policy.order.side_effect = lambda order, *, store: predecessor if order == "previous" else None
    args = Namespace(attempt_of="previous", zone=None if case == "missing-successor" else "app",
                     wo=None if case == "missing-successor" else
                     "different-successor" if case in ("successor-mismatch", "consumed-different") else "saved-successor")
    if case in ("absent", "unauthorized", "ambiguous", "successor-mismatch", "consumed-different",
                "unrelated-live", "unrelated-retired", "missing-successor", "landed-without-rejection",
                "chained-contradictory-root"):
        with pytest.raises(SystemExit) as refusal:
            cmd_wo_cut(ports, team, args)
        assert refusal.value.code != 0
        diagnostic = capsys.readouterr().err.lower()
        if case == "ambiguous":
            assert "submission-a" in diagnostic and "submission-b" in diagnostic
        elif case in ("absent", "landed-without-rejection"):
            assert message in diagnostic
        elif case == "unauthorized":
            assert "authoriz" in diagnostic
        elif case == "chained-contradictory-root":
            assert "predecessor-unverified" in diagnostic and "attempt_of" in diagnostic
            ports.history.add_zone_folder.assert_not_called()
        assert not ports.files.exists(path)
        if existing is not None:
            assert ports.files.read_text(existing) == '{"wo":"saved-successor","zone":"app","goal":"Unrelated","done":"Other"}'
        else:
            assert not ports.files.exists(team.wo_file("saved-successor"))
        for operation in (ports.feature_policy.cut, ports.rejection_history.consume, ports.history.add_request_folder):
            operation.assert_not_called()
    else:
        if case == "checkout-retry":
            ports.history.zit_lock = lambda *args, **kwargs: nullcontext()
            ports.try_exclusive = lambda *args, **kwargs: nullcontext(True)
            def checkout(repo, zone, target, *args, **kwargs):
                if ports.history.add_request_folder.call_count == 1:
                    raise JjError("checkout failed")
                ports.files.ensure_folder(target)
            ports.history.add_request_folder.side_effect = checkout
            with pytest.raises(SystemExit) as refusal:
                cmd_wo_cut(ports, team, args)
            assert refusal.value.code != 0 and not ports.files.exists(path)
            assert ports.feature_policy.cut.call_count == 1
            call, policy = ports.feature_policy.cut.call_args, ports.feature_policy.cut.call_args.kwargs
            registered = _OrderIdentity(call.args[0], policy["group"], policy.get("parent"), policy["goal"],
                                        policy["done_when"], policy.get("attempt_of"), tuple(policy.get("depends_on", ())))
            ports.feature_policy.order.side_effect = lambda order, *, store: (
                registered if order == registered.order else predecessor if order == "previous" else None)
            ports.rejection_history.consume.assert_not_called()
        cmd_wo_cut(ports, team, args)
        assert ports.files.exists(path)
        if retired is not None:
            assert ports.files.read_bytes(retired) == retired_bytes
            assert not any(ports.files.exists(p) for p in (team.wo_file("previous"), team.root / "wo/app/previous"))
        record = team.wo("saved-successor")
        assert (record["wo"], record["zone"], record["goal"], record["done"]) == (
            "saved-successor", "app", "Saved goal", "Landed done" if case == "landed-predecessor" else "Saved done")
        assert ports.history.add_request_folder.call_count == (2 if case == "checkout-retry" else 1)
        assert ports.feature_policy.cut.call_count == 1
        call = ports.feature_policy.cut.call_args
        assert (call.args[0], call.kwargs["attempt_of"], call.kwargs["group"], call.kwargs["goal"]) == (
            "saved-successor", "previous", "app", "Saved goal")
        ports.rejection_history.consume.assert_called_once_with(
            "original" if case == "chained-root" else "previous", "submission-a",
            successor="saved-successor", team_root=team.root)
        if case == "replay":
            entry.consumed_by = "saved-successor"
            ports.feature_policy.order.reset_mock()
            cmd_wo_cut(ports, team, args)
            ports.feature_policy.order.assert_not_called()
            assert ports.files.exists(path) and not ports.files.exists(team.root / "wo/app/previous")
            for operation in (ports.history.add_request_folder, ports.feature_policy.cut, ports.rejection_history.consume):
                assert operation.call_count == 1
    if case == "missing-successor":
        ports.rejection_history.entry_for_order.assert_not_called()
    else:
        ports.rejection_history.entry_for_order.assert_called_with("previous", team_root=team.root, successor=args.wo)
    ports.promotion.correction.assert_not_called()


@pytest.fixture
def feature_setup(attempt_case):
    ports, team, entry = attempt_case.ports, attempt_case.team, attempt_case.entry
    def setup():
        if not hasattr(Feature, "current_attempt") or "attempt_of" not in FeatureChild.__dataclass_fields__:
            pytest.skip("waiting for Shared's typed feature attempt chain")
        entry.intent.parent, entry.intent.dependencies = "parent", ("producer",)
        ports.rejection_history.entry_for_order.return_value = entry
        ports.git_history.init(str(team.repo))
        commit = ports.git_history.commit(team.repo, "producer", allow_empty=True)
        ports.git_history.create_branch(team.repo, "zone/producer-zone", commit)
        ports.git_history.create_branch(team.repo, "req/producer-zone/rwt-producer", commit)
        ports.wuji_base = lambda path: "merge-tip"
        ports.proc.programs["git"] = lambda inv: (0, Result(0, b"" if "diff" in inv.argv else b"zone-tip\n"))
        previous = {"id": "previous", "parent": "parent", "group": "app", "state": "closed",
                    "dependencies": [], "unmet_dependencies": [], "cleanup_pending": False}
        children = [previous, {"id": "producer", "parent": "parent", "group": "producer-zone", "state": "closed",
                               "dependencies": [], "unmet_dependencies": [], "cleanup_pending": False, "joined": commit}]
        feature_file = team.dir / "v55-features.json"
        team.save_record(feature_file, {"parent": {"parent": "parent", "children": children,
                                                  "parent_ready": False}})
    return setup


@pytest.mark.parametrize("feature,case,difference", [
    (feature, case, None) for feature in (False, True) for case in ("new", "match", "save-retry")
] + [(feature, "mismatch", difference) for feature in (False, True)
     for difference in ("order", "group", "goal", "done_when", "attempt_of") + (("parent", "dependencies") if feature else ())])
def test_cmd_wo_cut_attempt_policy_identity(attempt_case, feature_setup, capsys, feature, case, difference):
    ports, team, entry, path = attempt_case.ports, attempt_case.team, attempt_case.entry, attempt_case.path
    ports.rejection_history.entry_for_order.return_value = entry
    feature_file = team.dir / "v55-features.json"
    if feature:
        feature_setup()
    expected = _OrderIdentity("saved-successor", "app", "parent" if feature else None, "Saved goal", "Saved done",
                             "previous", ("producer",) if feature else ())
    foreign_values = {"order": "Saved-Successor", "group": "foreign-zone", "goal": "Foreign goal", "done_when": "Foreign done",
                      "attempt_of": "other-previous", "parent": "foreign-parent", "dependencies": ("other",)}
    foreign = replace(expected, **{difference: foreign_values[difference]}) if difference else expected
    orders = {expected.order: foreign if case == "mismatch" else expected} if case in ("match", "mismatch") else {}
    predecessor = _OrderIdentity("previous", "app", "parent" if feature else None, "Saved goal", "Saved done",
                                 None, ("producer",) if feature else ())
    ports.feature_policy.order = Mock(side_effect=lambda order, *, store: predecessor if order == "previous"
                                      else orders.get(order))
    if feature and case == "save-retry":
        features = json.loads(ports.files.read_text(feature_file))
        current = features["parent"]
        current["children"].insert(0, {**current["children"][0], "id": "old"})
        current["children"][1]["attempt_of"], current["corrected"] = "old", True
        team.save_record(feature_file, features)

    if feature:
        def feature_view(parent, *, store):
            children = json.loads(ports.files.read_text(feature_file))["parent"]["children"]
            answer = [{key: child.get(key) for key in ("id", "group", "state", "dependencies", "unmet_dependencies",
                                                       "cleanup_pending", "attempt_of")} for child in children]
            if "saved-successor" in orders and not any(child["id"] == "saved-successor" for child in answer):
                answer.append({"id": "saved-successor", "group": "app", "state": "cut",
                               "dependencies": ["producer"], "unmet_dependencies": [], "cleanup_pending": False,
                               "attempt_of": "previous"})
            return Feature.from_answer({"parent": parent, "children": answer, "parent_ready": False})
        ports.feature_policy.feature = Mock(side_effect=feature_view)

    def register(order, *, store, group, goal, done_when, at, actor, parent=None, depends_on=(), attempt_of=None, **kwargs):
        if order in orders:
            raise PolicyFault("record-exists")
        orders[order] = _OrderIdentity(order, group, parent, goal, done_when, attempt_of, tuple(depends_on))
        return {}

    ports.feature_policy.cut = Mock(side_effect=register)
    save_wo = team.save_wo
    team.save_wo = Mock(wraps=save_wo)
    if case == "save-retry":
        ports.history.zit_lock = lambda *args, **kwargs: nullcontext()
        ports.try_exclusive = lambda *args, **kwargs: nullcontext(True)
        def save_once(record):
            if record.get("wo") == "saved-successor" and not team.save_wo.failed:
                team.save_wo.failed = True
                raise ValueError("save interrupted")
            return save_wo(record)
        team.save_wo = Mock(side_effect=save_once)
        team.save_wo.failed = False
    previous, feature_before = ports.files.read_bytes(team.wo_file("previous")), ports.files.read_bytes(feature_file) if feature else None
    args = Namespace(attempt_of="previous", zone="app", wo="saved-successor")
    if case == "mismatch":
        with pytest.raises(SystemExit) as refusal:
            cmd_wo_cut(ports, team, args)
        assert refusal.value.code != 0 and difference in capsys.readouterr().err
        if feature:
            assert ports.files.read_bytes(feature_file) == feature_before
        for operation in (team.save_wo, ports.feature_policy.cut, ports.history.add_zone_folder,
                          ports.history.add_request_folder, ports.rejection_history.consume):
            operation.assert_not_called()
        assert not any(ports.files.exists(p) for p in (team.wo_file("saved-successor"), path))
    else:
        if case == "save-retry":
            with pytest.raises((ValueError, SystemExit)):
                cmd_wo_cut(ports, team, args)
            assert orders == {"saved-successor": expected} and not ports.files.exists(team.wo_file("saved-successor"))
            if feature:
                assert ports.files.read_bytes(feature_file) == feature_before
            ports.rejection_history.consume.assert_not_called()
        cmd_wo_cut(ports, team, args)
        assert orders == {"saved-successor": expected}
        assert ports.feature_policy.cut.call_count == (0 if case == "match" else 1)
        assert ports.files.exists(path) and team.wo("saved-successor")["goal"] == "Saved goal"
        if feature and case == "save-retry":
            children = json.loads(ports.files.read_text(feature_file))["parent"]["children"]
            assert [child["id"] for child in children] == ["old", "previous", "producer", "saved-successor"]
        assert ports.history.add_request_folder.call_count == 1
        ports.rejection_history.consume.assert_called_once_with("previous", "submission-a", successor="saved-successor", team_root=team.root)
    assert ports.files.read_bytes(team.wo_file("previous")) == previous
