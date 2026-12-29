from argparse import Namespace
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.wo_trees.cut import cmd_wo_cut
from dan.model.process import Result


@pytest.fixture
def attempt_case(landing_case):
    ports, team = landing_case
    team.m["land"] = {"enabled": True, "seed_index": False}
    team.zones = {"app": ["app"]}
    team.save_wo({"wo": "previous", "zone": "app", "goal": "Saved goal", "done": "Saved done"})
    ports.files.ensure_folder(team.repo / ".git")
    ports.files.write_text(team.dir / "ccwuji-setup.json", "{}")
    ports.proc.programs["git"] = lambda _: (0, Result(0, b"zone-tip\n"))
    ports.history.exclusive = lambda _: nullcontext()
    ports.history.file_list = lambda *_: ["app/source.py"]
    ports.history.add_zone_folder = Mock(
        side_effect=lambda repo, path, *args, **kwargs: ports.files.ensure_folder(path)
    )
    ports.history.add_request_folder = Mock(
        side_effect=lambda repo, zone, path, *args, **kwargs: ports.files.ensure_folder(path)
    )
    ports.history.widen_folder = Mock()
    ports.ensure_zone_branch = lambda team, zone: "zone/" + zone
    ports.build_dirs = lambda _: []
    ports.exclude = Mock()
    ports.actor = "coordinator"
    ports.rejection_history = SimpleNamespace(entry_for_order=Mock())
    ports.promotion = SimpleNamespace(cut=Mock(return_value={}), correction=Mock())
    intent = SimpleNamespace(goal="Saved goal", part="app", parent=None, dependencies=())
    outcome = SimpleNamespace(number=7, successor="saved-successor", disposition="issue", replay=False)
    rejection = SimpleNamespace(order="previous", submission_id="submission-a", revision="rejected-revision",
                                evidence=("review",), at="2026-12-29T11:00:00Z")
    entry = SimpleNamespace(root="opaque-root", submission_id="submission-a", intent=intent,
                            rejections=(rejection,), outcome=outcome, authorization=None)
    return SimpleNamespace(ports=ports, team=team, entry=entry,
                           path=team.root / "wo/app/saved-successor")


@pytest.mark.parametrize(
    "case", ["absent", "unauthorized", "issue", "authorized-refer", "replay", "ambiguous"]
)
def test_cmd_wo_cut_attempt_of(attempt_case, capsys, case):
    ports, team, entry, path = attempt_case.ports, attempt_case.team, attempt_case.entry, attempt_case.path
    if case == "absent":
        ports.rejection_history.entry_for_order.return_value = None
    elif case == "ambiguous":
        errors = pytest.importorskip("dan.model.errors")
        error = getattr(errors, "RejectionHistoryError", None)
        if error is None:
            pytest.skip("shared rejection-history error is not deployed")
        ports.rejection_history.entry_for_order.side_effect = error("ambiguous: submission-a, submission-b")
    else:
        if case in ("unauthorized", "authorized-refer"):
            entry.outcome.disposition = "refer"
        if case == "authorized-refer":
            entry.authorization = ("designer", "2026-12-29T12:00:00Z")
        ports.rejection_history.entry_for_order.return_value = entry

    args = Namespace(attempt_of="previous", zone=None, wo=None)
    if case in ("absent", "unauthorized", "ambiguous"):
        with pytest.raises(SystemExit) as refusal:
            cmd_wo_cut(ports, team, args)
        assert refusal.value.code != 0
        diagnostic = capsys.readouterr().err.lower()
        if case == "ambiguous":
            assert "submission-a" in diagnostic and "submission-b" in diagnostic
        elif case == "unauthorized":
            assert "authoriz" in diagnostic
        else:
            assert "reject" in diagnostic
        assert not ports.files.exists(path)
        assert not ports.files.exists(team.wo_file("saved-successor"))
        ports.promotion.cut.assert_not_called()
        ports.history.add_request_folder.assert_not_called()
    else:
        cmd_wo_cut(ports, team, args)
        assert ports.files.exists(path)
        record = team.wo("saved-successor")
        assert (record["wo"], record["zone"], record["goal"], record["done"]) == (
            "saved-successor", "app", "Saved goal", "Saved done"
        )
        assert ports.history.add_request_folder.call_count == 1
        assert ports.promotion.cut.call_count == 1
        call = ports.promotion.cut.call_args
        assert call.args[0] == "saved-successor"
        assert call.kwargs["attempt_of"] == "previous"
        assert call.kwargs["group"] == "app"
        assert call.kwargs["goal"] == "Saved goal"
        if case == "replay":
            with pytest.raises(SystemExit):
                cmd_wo_cut(ports, team, args)
            assert ports.files.exists(path)
            assert ports.history.add_request_folder.call_count == 1
            assert ports.promotion.cut.call_count == 1
    ports.rejection_history.entry_for_order.assert_called_with("previous", team_root=team.root)
    ports.promotion.correction.assert_not_called()
