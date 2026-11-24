#!/opt/homebrew/bin/python3 -u
"""v5.4 landing refuses queue-time tips whose work-order branches moved."""
import contextlib
import datetime as dt
import importlib
import io
import json
import os
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_moved_tip")

OLD = "1111111111222222222233333333334444444444"
NEW = "aaaaaaaaaabbbbbbbbbbccccccccccdddddddddd"
AMENDED = "eeeeeeeeeefffffffff00000000001111111111"
OTHER = "9999999999888888888877777777776666666666"


def team_at(root):
    manifest = root / "sample.toml"
    manifest.write_text(f'repo = "{root / "repo"}"\nworktree_root = "{root / "team"}"\n'
                        'guard = "Kong"\n[[lanes]]\nname = "A"\npath = "A"\n'
                        '[[lanes]]\nname = "B"\npath = "B"\n[land]\norchestrator = "Skippy"\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    return team


def queue(team, members):
    for wo, zone, tip in members:
        team.save_wo({"wo": wo, "zone": zone, "branch": f"wo/{zone}/{wo}",
                      "tree": str(team.root / wo), "base": "base", "tip": tip})
    wo, zone, tip = members[0]
    entry = {"wo": wo, "wos": [w for w, _, _ in members], "tip": tip, "base": "base",
             "zones": [z for _, z, _ in members], "review": "land", "state": "waiting"}
    if len(members) > 1:
        entry["tips"] = [[w, t] for w, _, t in members]
    path = team.dir / "queue" / f"{wo}.json"
    path.write_text(json.dumps(entry))
    return path


@contextlib.contextmanager
def landing_fakes(heads):
    with contextlib.ExitStack() as stack:
        calls = {}
        calls["head"] = stack.enter_context(patch.object(
            cl, "lane_branch_head", create=True, side_effect=lambda repo, branch: heads.get(branch)))
        for name, result in (("v54_orc_refusal", None), ("integration_holders", []),
                             ("out", "landing-old"), ("merge_landing_member", ("merged", [])),
                             ("move_landing", True), ("landing_recheck", False),
                             ("record_landing_members", [{"recheck": False}]),
                             ("landing_bookkeeping", None), ("cleanup_landing", None)):
            calls[name] = stack.enter_context(patch.object(cl, name, return_value=result))
        stack.enter_context(patch.object(subprocess, "run", side_effect=AssertionError("unexpected subprocess")))
        yield calls


@pytest.fixture
def team(tmp_path):
    return team_at(tmp_path)


# The landing steps a held entry never reaches.
LANDING_STEPS = ("v54_orc_refusal", "integration_holders", "merge_landing_member", "move_landing",
                 "record_landing_members", "cleanup_landing", "landing_bookkeeping")


def assert_moved_hold(hold, moved):
    """share/lane_hold_moved.py writes {"by": "codeteam-land", "at", "because"} naming the moved members, "at" as local
    ISO time to the second with its UTC offset."""
    assert isinstance(hold, dict), hold
    assert hold["by"] == "codeteam-land", hold
    at = dt.datetime.fromisoformat(hold["at"])
    assert at.tzinfo is not None and at.microsecond == 0, hold
    assert hold["because"] == f"branches moved past their queued tips: {moved}", hold


@pytest.mark.parametrize("head,short_head", [(NEW, "aaaaaaaaaa"), (AMENDED, "eeeeeeeeee")],
                         ids=["descendant", "amended"])
def test_moved_tip_holds_entry_before_landing(team, head, short_head):
    p = queue(team, [("w", "A", OLD)])
    stderr = io.StringIO()
    with landing_fakes({"wo/A/w": head}) as calls, contextlib.redirect_stderr(stderr):
        result = cl.land_entry(team, p)
    assert result == 5
    assert p.exists()
    assert_moved_hold(json.loads(p.read_text())["hold"], f"w 1111111111 -> {short_head}")
    calls["head"].assert_called_once_with(team.repo, "wo/A/w")
    for name in LANDING_STEPS:
        calls[name].assert_not_called()
    team.notify.assert_called_once()
    to, kind, text = team.notify.call_args.args
    assert (to, kind) == ("Coord-A", "NOTE")
    assert "w" in text and "land-cancel w, then land w" in text
    assert all(value in stderr.getvalue() for value in
               (f"w 1111111111 -> {short_head}", "land-cancel w, then land w"))


def test_set_only_reports_and_notifies_moved_member(team):
    p = queue(team, [("w1", "A", OLD), ("w2", "B", OTHER)])
    stderr = io.StringIO()
    with landing_fakes({"wo/A/w1": OLD, "wo/B/w2": NEW}) as calls, contextlib.redirect_stderr(stderr):
        result = cl.land_entry(team, p)
    assert result == 5
    assert p.exists()
    assert_moved_hold(json.loads(p.read_text())["hold"], "w2 9999999999 -> aaaaaaaaaa")
    assert calls["head"].call_count == 2
    for name in LANDING_STEPS:
        calls[name].assert_not_called()
    team.notify.assert_called_once()
    to, kind, text = team.notify.call_args.args
    assert (to, kind) == ("Coord-B", "NOTE")
    assert "w2" in text and "land-cancel w2, then land w2" in text
    assert all(value in stderr.getvalue() for value in
               ("w2 9999999999 -> aaaaaaaaaa", "land-cancel w1, then land w1"))
    assert "1111111111" not in stderr.getvalue()


@pytest.mark.parametrize("branch", [True, False], ids=["unmoved-tip", "record-without-branch"])
def test_entry_still_lands(team, branch):
    p = queue(team, [("w", "A", OLD)])
    if not branch:
        rec = team.wo("w")
        del rec["branch"]
        team.save_wo(rec)
    with landing_fakes({"wo/A/w": OLD} if branch else {}) as calls:
        assert cl.land_entry(team, p) == 0
    calls["move_landing"].assert_called_once_with(team, "merged", "landing-old")
    assert not p.exists()
    team.notify.assert_not_called()


def owed(team, wo, zone, tip):
    path = queue(team, [(wo, zone, tip)])
    entry = json.loads(path.read_text())
    entry["integration"] = "owed"
    path.write_text(json.dumps(entry))
    return path


def test_advance_queue_holds_moved_entry_and_batches_the_rest(team):
    moved = owed(team, "w1", "A", OLD)
    kept = owed(team, "w2", "B", OTHER)
    stderr = io.StringIO()
    with patch.object(cl, "Lock", return_value=contextlib.nullcontext()), patch.object(cl, "prune_queue"), \
            patch.object(cl, "positions_hold", return_value=False), patch.object(cl, "retry_zone_moves"), \
            patch.object(cl, "queue_batch", return_value=True) as batch, \
            patch.object(cl, "lane_branch_head", create=True,
                         side_effect=lambda repo, branch: {"wo/A/w1": NEW, "wo/B/w2": OTHER}.get(branch)), \
            patch.object(subprocess, "run", side_effect=AssertionError("unexpected subprocess")), \
            contextlib.redirect_stderr(stderr):
        assert cl.advance_queue(team) is True
    assert_moved_hold(json.loads(moved.read_text())["hold"], "w1 1111111111 -> aaaaaaaaaa")
    assert "hold" not in json.loads(kept.read_text())
    team.notify.assert_called_once()
    assert team.notify.call_args.args[:2] == ("Coord-A", "NOTE")
    assert batch.call_args.args[:2] == (team, [kept])
    assert "1111111111 -> aaaaaaaaaa" in stderr.getvalue()


@pytest.mark.parametrize("head,present,absent", [
    (NEW, ("w is already queued", "(1111111111 -> aaaaaaaaaa)", "land-cancel w, then land w"), ()),
    (OLD, ("w is already queued",), ("land-cancel",)),
], ids=["moved", "unmoved"])
def test_queued_order_refusal(team, head, present, absent):
    queue(team, [("w", "A", OLD)])
    stderr = io.StringIO()
    with landing_fakes({"wo/A/w": head}), contextlib.redirect_stderr(stderr), pytest.raises(SystemExit) as exc:
        cl._refuse_unlandable_set(team, ["w"])
    assert exc.value.code == 5
    assert all(value in stderr.getvalue() for value in present)
    assert all(value not in stderr.getvalue() for value in absent)


def test_wrong_finding_feature_names_each_pending_other_feature(team):
    for wo, feature, state in (("w1", "feature-G", "pending"), ("w2", "feature-H", "pending"),
                               ("w3", "feature-I", "land")):
        row = {"stage": 3, "wo": wo, "feature": feature, "state": state, "reviewers": {"Kong": "pending"}}
        (team.dir / "reviews" / f"{wo}.json").write_text(json.dumps(row))
    stderr = io.StringIO()
    with patch.dict(os.environ, CODETEAM_SESSION="Kong"), contextlib.redirect_stderr(stderr), \
            patch.object(subprocess, "run", side_effect=AssertionError("unexpected subprocess")), \
            pytest.raises(SystemExit) as exc:
        cl.cmd_finding(team, SimpleNamespace(feature="feature-F", wo=["w1", "w2", "w3"]))
    assert exc.value.code == 5
    text = stderr.getvalue()
    assert "feature feature-F has no work orders under review" in text
    assert "w1 is under review in feature feature-G" in text
    assert "w2 is under review in feature feature-H" in text
    assert "w3 is under review" not in text


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
