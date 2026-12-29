import json
from argparse import Namespace
from contextlib import nullcontext
from dataclasses import dataclass, fields, replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.wo_trees.cut import cmd_wo_cut
from dan.model.errors import JjError
from dan.model.policy_fault import PolicyFault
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


@dataclass(frozen=True)
class _FeatureView:
    children: tuple[SimpleNamespace, ...]

    def current_attempt(self, child):
        if any(item.id == "saved-successor" for item in self.children):
            return {"old": "saved-successor", "previous": "saved-successor"}.get(child, child)
        return {"old": "previous"}.get(child, child)


@pytest.fixture
def attempt_case(landing_case):
    ports, team = landing_case
    team.m["land"] = {"enabled": True, "seed_index": False}
    team.zones = {"app": ["app"]}
    team.save_wo({"wo": "previous", "zone": "app", "goal": "Previous goal", "done": "Saved done"})
    ports.files.ensure_folder(team.repo / ".git")
    ports.files.write_text(team.dir / "ccwuji-setup.json", "{}")
    ports.proc.programs["git"] = lambda _: (0, Result(0, b"zone-tip\n"))
    ports.history.exclusive = lambda _: nullcontext()
    ports.history.file_list = lambda *_: ["app/source.py"]
    ports.history.add_zone_folder = Mock(side_effect=lambda repo, path, *args, **kwargs: ports.files.ensure_folder(path))
    ports.history.add_request_folder = Mock(side_effect=lambda repo, zone, path, *args, **kwargs: ports.files.ensure_folder(path))
    ports.history.widen_folder = Mock()
    ports.ensure_zone_branch = lambda team, zone: "zone/" + zone
    ports.build_dirs = lambda _: []
    ports.exclude = Mock()
    ports.actor = "coordinator"
    ports.rejection_history = SimpleNamespace(entry_for_order=Mock(), consume=Mock())
    ports.feature_policy = SimpleNamespace(cut=Mock(return_value={}), order=Mock(return_value=None))
    ports.promotion_store = team.root / "ccwko/store"
    ports.promotion = SimpleNamespace(correction=Mock())
    intent = SimpleNamespace(goal="Saved goal", part="feature-part", parent=None, dependencies=())
    outcome = SimpleNamespace(number=7, successor="saved-successor", disposition="issue", replay=False)
    rejection = SimpleNamespace(order="previous", submission_id="submission-a", revision="rejected-revision",
                                evidence=("review",), at="2026-12-29T11:00:00Z")
    entry = SimpleNamespace(root="opaque-root", submission_id="submission-a", intent=intent,
                            rejections=(rejection,), outcome=outcome, authorization=None, consumed_by=None)
    return SimpleNamespace(ports=ports, team=team, entry=entry,
                           path=team.root / "wo/app/saved-successor")


@pytest.mark.parametrize("case", [
    "absent", "unauthorized", "ambiguous", "issue", "authorized-refer", "replay",
    "successor-mismatch", "consumed-different", "unrelated-live", "unrelated-retired",
    "retired-predecessor", "checkout-retry", "missing-successor"])
def test_cmd_wo_cut_attempt_of(attempt_case, capsys, case):
    ports, team, entry, path = attempt_case.ports, attempt_case.team, attempt_case.entry, attempt_case.path
    if case in ("absent", "ambiguous"):
        message = {"absent": "no rejection for previous",
                   "ambiguous": "multiple candidates: submission-a, submission-b"}[case]
        ports.rejection_history.entry_for_order.side_effect = ValueError(message)
    else:
        if case in ("unauthorized", "authorized-refer"):
            entry.outcome.disposition = "refer"
        if case == "authorized-refer":
            entry.authorization = ("designer", "2026-12-29T12:00:00Z")
        elif case == "consumed-different":
            entry.consumed_by = "saved-successor"
        def lookup(order, *, team_root, successor=None):
            if entry.consumed_by is not None and successor != entry.consumed_by:
                raise ValueError("no current rejection: submission-a")
            return entry
        ports.rejection_history.entry_for_order.side_effect = lookup
    retired = None
    if case == "retired-predecessor":
        ports.files.remove(team.wo_file("previous"))
        retired = team.wo_file("previous").with_suffix(".retired.json")
        team.save_record(retired, {"wo": "previous", "zone": "app", "goal": "Previous goal", "done": "Saved done"})
        retired_bytes = ports.files.read_bytes(retired)
    existing = None
    if case in ("unrelated-live", "unrelated-retired"):
        existing = team.wo_file("saved-successor")
        if case == "unrelated-retired":
            existing = existing.with_suffix(".retired.json")
        ports.files.write_text(existing, '{"wo":"saved-successor","zone":"app","goal":"Unrelated","done":"Other"}')
    args = Namespace(attempt_of="previous", zone=None if case == "missing-successor" else "app",
                     wo=None if case == "missing-successor" else
                     "different-successor" if case in ("successor-mismatch", "consumed-different") else "saved-successor")
    if case in ("absent", "unauthorized", "ambiguous", "successor-mismatch", "consumed-different",
                "unrelated-live", "unrelated-retired", "missing-successor"):
        with pytest.raises(SystemExit) as refusal:
            cmd_wo_cut(ports, team, args)
        assert refusal.value.code != 0
        diagnostic = capsys.readouterr().err.lower()
        if case == "ambiguous":
            assert "submission-a" in diagnostic and "submission-b" in diagnostic
        elif case == "absent":
            assert message in diagnostic
        elif case == "unauthorized":
            assert "authoriz" in diagnostic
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
            assert refusal.value.code != 0
            assert not ports.files.exists(path)
            assert ports.feature_policy.cut.call_count == 1
            call = ports.feature_policy.cut.call_args
            policy = call.kwargs
            registered = _OrderIdentity(call.args[0], policy["group"], policy.get("parent"), policy["goal"],
                                        policy["done_when"], policy.get("attempt_of"), tuple(policy.get("depends_on", ())))
            ports.feature_policy.order.side_effect = lambda order, *, store: registered if order == registered.order else None
            ports.rejection_history.consume.assert_not_called()
        cmd_wo_cut(ports, team, args)
        assert ports.files.exists(path)
        if retired is not None:
            assert ports.files.read_bytes(retired) == retired_bytes
            assert not ports.files.exists(team.wo_file("previous"))
            assert not ports.files.exists(team.root / "wo/app/previous")
        record = team.wo("saved-successor")
        assert (record["wo"], record["zone"], record["goal"], record["done"]) == ("saved-successor", "app", "Saved goal", "Saved done")
        assert ports.history.add_request_folder.call_count == (2 if case == "checkout-retry" else 1)
        assert ports.feature_policy.cut.call_count == 1
        call = ports.feature_policy.cut.call_args
        assert (call.args[0], call.kwargs["attempt_of"], call.kwargs["group"], call.kwargs["goal"]) == (
            "saved-successor", "previous", "app", "Saved goal")
        ports.rejection_history.consume.assert_called_once_with("opaque-root", "submission-a", successor="saved-successor", team_root=team.root)
        if case == "replay":
            entry.consumed_by = "saved-successor"
            ports.feature_policy.order.reset_mock()
            cmd_wo_cut(ports, team, args)
            ports.feature_policy.order.assert_not_called()
            assert ports.files.exists(path)
            assert not ports.files.exists(team.root / "wo/app/previous")
            assert ports.history.add_request_folder.call_count == 1
            assert ports.feature_policy.cut.call_count == 1
            assert ports.rejection_history.consume.call_count == 1
    if case == "missing-successor":
        ports.rejection_history.entry_for_order.assert_not_called()
    else:
        ports.rejection_history.entry_for_order.assert_called_with("previous", team_root=team.root, successor=args.wo)
    ports.promotion.correction.assert_not_called()


@pytest.fixture
def feature_setup(attempt_case):
    ports, team, entry = attempt_case.ports, attempt_case.team, attempt_case.entry

    def setup(holder="closed"):
        entry.intent.parent, entry.intent.dependencies = "parent", ("producer",)
        ports.rejection_history.entry_for_order.return_value = entry
        ports.git_history.init(str(team.repo))
        commit = ports.git_history.commit(team.repo, "producer", allow_empty=True)
        ports.git_history.create_branch(team.repo, "zone/producer-zone", commit)
        ports.git_history.create_branch(team.repo, "req/producer-zone/rwt-producer", commit)
        ports.wuji_base = lambda path: "merge-tip"
        ports.proc.programs["git"] = lambda inv: (0, Result(0, b"" if "diff" in inv.argv else b"zone-tip\n"))
        previous = {"id": "previous", "parent": "parent", "group": "app",
                    "state": "closed" if holder == "other-current" else holder,
                    "dependencies": [], "unmet_dependencies": [], "cleanup_pending": False}
        children = [previous, {"id": "producer", "parent": "parent", "group": "producer-zone", "state": "closed",
                               "dependencies": [], "unmet_dependencies": [], "cleanup_pending": False, "joined": commit}]
        if holder == "other-current":
            children.append({**previous, "id": "other", "state": "cut", "attempt_of": "previous"})
        current = "other" if holder == "other-current" else "saved-successor"
        ports.feature_policy.feature = Mock(return_value=SimpleNamespace(
            children=[SimpleNamespace(id=child, attempt_of=None if child == "previous" else "previous")
                      for child in ("previous", current)],
            current_attempt=lambda child: current if child == "previous" else child))
        feature_file = team.dir / "v55-features.json"
        team.save_record(feature_file, {"parent": {"parent": "parent", "children": children,
                                                  "parent_ready": False, "corrected": holder == "other-current"}})
        return previous, children, feature_file

    return setup


@pytest.mark.parametrize("holder,admitted", [
    ("closed", True), ("withdrawn", True), ("cut", False), ("other-current", False),
])
def test_cmd_wo_cut_attempt_feature_slot(attempt_case, feature_setup, capsys, holder, admitted):
    ports, team, entry, path = attempt_case.ports, attempt_case.team, attempt_case.entry, attempt_case.path
    previous, children, feature_file = feature_setup(holder)
    predecessor = team.wo("previous")
    args = Namespace(attempt_of="previous", zone="app", wo="saved-successor")
    if admitted:
        cmd_wo_cut(ports, team, args)
        assert ports.files.exists(path)
        assert team.wo("saved-successor")["parent"] == "parent"
        assert team.wo("saved-successor")["dependencies"] == ["producer"]
        cut_fields = ports.feature_policy.cut.call_args.kwargs
        assert (cut_fields["depends_on"], cut_fields["parent"], cut_fields["group"], cut_fields["attempt_of"]) == (
            ["producer"], "parent", "app", "previous")
        assert ports.feature_policy.cut.call_count == 1
        saved = json.loads(ports.files.read_text(feature_file))["parent"]["children"]
        assert saved[0] == previous
        assert saved[-1]["id"] == "saved-successor"
        assert saved[-1]["dependencies"] == ["producer"]
    else:
        with pytest.raises(SystemExit) as refusal:
            cmd_wo_cut(ports, team, args)
        assert refusal.value.code != 0
        assert "group-taken" in capsys.readouterr().err
        assert not ports.files.exists(path)
        ports.feature_policy.cut.assert_not_called()
        ports.history.add_request_folder.assert_not_called()
        assert json.loads(ports.files.read_text(feature_file))["parent"]["children"] == children
    assert team.wo("previous") == predecessor


@pytest.mark.parametrize("feature,case,difference", [
    (feature, case, None) for feature in (False, True) for case in ("new", "match", "save-retry")
] + [
    (feature, "mismatch", difference)
    for feature in (False, True)
    for difference in ("order", "group", "goal", "done_when", "attempt_of") + (("parent", "dependencies") if feature else ())
])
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
    ports.feature_policy.order = Mock(side_effect=lambda order, *, store: orders.get(order))
    if feature and case == "save-retry":
        features = json.loads(ports.files.read_text(feature_file))
        current = features["parent"]
        current["children"].insert(0, {**current["children"][0], "id": "old"})
        current["children"][1]["attempt_of"] = "old"
        current["corrected"] = True
        team.save_record(feature_file, features)
        children = (SimpleNamespace(id="old", attempt_of=None), SimpleNamespace(id="previous", attempt_of="old"))
        candidate = (SimpleNamespace(id="saved-successor", attempt_of="previous"),)
        ports.feature_policy.feature = Mock(side_effect=lambda parent, *, store: _FeatureView(
            children + (candidate if "saved-successor" in orders else ())))

    def register(order, *, store, group, goal, done_when, at, actor, parent=None, depends_on=(), attempt_of=None, **kwargs):
        if order in orders:
            raise PolicyFault("record-exists")
        orders[order] = _OrderIdentity(order, group, parent, goal, done_when, attempt_of, tuple(depends_on))
        return {}

    ports.feature_policy.cut = Mock(side_effect=register)
    save_wo = team.save_wo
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
    else:
        team.save_wo = Mock(wraps=save_wo)
    previous = ports.files.read_bytes(team.wo_file("previous"))
    feature_before = ports.files.read_bytes(feature_file) if feature else None
    args = Namespace(attempt_of="previous", zone="app", wo="saved-successor")
    if case == "mismatch":
        with pytest.raises(SystemExit) as refusal:
            cmd_wo_cut(ports, team, args)
        assert refusal.value.code != 0
        diagnostic = capsys.readouterr().err
        assert difference in diagnostic
        if feature:
            assert ports.files.read_bytes(feature_file) == feature_before
        for operation in (team.save_wo, ports.feature_policy.cut, ports.history.add_zone_folder,
                          ports.history.add_request_folder, ports.rejection_history.consume):
            operation.assert_not_called()
        assert not ports.files.exists(team.wo_file("saved-successor"))
        assert not ports.files.exists(path)
    else:
        if case == "save-retry":
            with pytest.raises((ValueError, SystemExit)):
                cmd_wo_cut(ports, team, args)
            assert orders == {"saved-successor": expected}
            assert not ports.files.exists(team.wo_file("saved-successor"))
            if feature:
                assert ports.files.read_bytes(feature_file) == feature_before
            ports.rejection_history.consume.assert_not_called()
        cmd_wo_cut(ports, team, args)
        assert orders == {"saved-successor": expected}
        assert ports.feature_policy.cut.call_count == (0 if case == "match" else 1)
        assert ports.files.exists(path)
        assert team.wo("saved-successor")["goal"] == "Saved goal"
        if feature and case == "save-retry":
            children = json.loads(ports.files.read_text(feature_file))["parent"]["children"]
            assert [child["id"] for child in children] == ["old", "previous", "producer", "saved-successor"]
        assert ports.history.add_request_folder.call_count == 1
        ports.rejection_history.consume.assert_called_once_with("opaque-root", "submission-a", successor="saved-successor", team_root=team.root)
    assert ports.files.read_bytes(team.wo_file("previous")) == previous
