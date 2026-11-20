#!/opt/homebrew/bin/python3 -u
"""v5.4 landing refuses queue-time tips whose work-order branches moved."""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_moved_tip", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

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


def assert_moved(head, short_head):
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        p = queue(team, [("w", "A", OLD)])
        stderr = io.StringIO()
        with landing_fakes({"wo/A/w": head}) as calls, contextlib.redirect_stderr(stderr):
            result = cl.land_entry(team, p)
        assert result == 5
        assert p.exists() and json.loads(p.read_text())["hold"] is True
        calls["head"].assert_called_once_with(team.repo, "wo/A/w")
        for name in ("v54_orc_refusal", "integration_holders", "merge_landing_member", "move_landing",
                     "record_landing_members", "cleanup_landing", "landing_bookkeeping"):
            calls[name].assert_not_called()
        team.notify.assert_called_once()
        to, kind, text = team.notify.call_args.args
        assert (to, kind) == ("Coord-A", "NOTE")
        assert "w" in text and "land-cancel w, then land w" in text
        assert all(value in stderr.getvalue() for value in
                   (f"w 1111111111 -> {short_head}", "land-cancel w, then land w"))


def test_descendant_tip_holds_entry_before_landing():
    assert_moved(NEW, "aaaaaaaaaa")


def test_amended_tip_holds_entry_before_landing():
    assert_moved(AMENDED, "eeeeeeeeee")


def test_set_only_reports_and_notifies_moved_member():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        p = queue(team, [("w1", "A", OLD), ("w2", "B", OTHER)])
        stderr = io.StringIO()
        with landing_fakes({"wo/A/w1": OLD, "wo/B/w2": NEW}) as calls, contextlib.redirect_stderr(stderr):
            result = cl.land_entry(team, p)
        assert result == 5
        assert p.exists() and json.loads(p.read_text())["hold"] is True
        assert calls["head"].call_count == 2
        for name in ("v54_orc_refusal", "integration_holders", "merge_landing_member", "move_landing",
                     "record_landing_members", "cleanup_landing", "landing_bookkeeping"):
            calls[name].assert_not_called()
        team.notify.assert_called_once()
        to, kind, text = team.notify.call_args.args
        assert (to, kind) == ("Coord-B", "NOTE")
        assert "w2" in text and "land-cancel w2, then land w2" in text
        assert all(value in stderr.getvalue() for value in
                   ("w2 9999999999 -> aaaaaaaaaa", "land-cancel w1, then land w1"))
        assert "1111111111" not in stderr.getvalue()


def test_unmoved_tip_still_lands():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        p = queue(team, [("w", "A", OLD)])
        with landing_fakes({"wo/A/w": OLD}) as calls:
            assert cl.land_entry(team, p) == 0
        calls["move_landing"].assert_called_once_with(team, "merged", "landing-old")
        assert not p.exists()
        team.notify.assert_not_called()


def test_record_without_branch_still_lands():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        p = queue(team, [("w", "A", OLD)])
        rec = team.wo("w")
        del rec["branch"]
        team.save_wo(rec)
        with landing_fakes({}) as calls:
            assert cl.land_entry(team, p) == 0
        calls["move_landing"].assert_called_once_with(team, "merged", "landing-old")
        team.notify.assert_not_called()


def owed(team, wo, zone, tip):
    path = queue(team, [(wo, zone, tip)])
    entry = json.loads(path.read_text())
    entry["integration"] = "owed"
    path.write_text(json.dumps(entry))
    return path


def test_advance_queue_holds_moved_entry_and_batches_the_rest():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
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
        assert json.loads(moved.read_text())["hold"] is True
        assert "hold" not in json.loads(kept.read_text())
        team.notify.assert_called_once()
        assert team.notify.call_args.args[:2] == ("Coord-A", "NOTE")
        assert batch.call_args.args[:2] == (team, [kept])
        assert "1111111111 -> aaaaaaaaaa" in stderr.getvalue()


def queued_error(head):
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        queue(team, [("w", "A", OLD)])
        stderr = io.StringIO()
        with landing_fakes({"wo/A/w": head}), contextlib.redirect_stderr(stderr):
            try:
                cl._refuse_unlandable_set(team, ["w"])
            except SystemExit as exc:
                assert exc.code == 5
            else:
                raise AssertionError("queued work order was accepted")
        return stderr.getvalue()


def test_queued_moved_order_explains_cancel_and_reland():
    text = queued_error(NEW)
    assert all(value in text for value in ("w is already queued", "(1111111111 -> aaaaaaaaaa)",
                                           "land-cancel w, then land w"))


def test_queued_unmoved_order_keeps_plain_refusal():
    text = queued_error(OLD)
    assert "w is already queued" in text
    assert "land-cancel" not in text


def test_wrong_finding_feature_names_each_pending_other_feature():
    with tempfile.TemporaryDirectory() as tmp:
        team = team_at(Path(tmp))
        for wo, feature, state in (("w1", "feature-G", "pending"), ("w2", "feature-H", "pending"),
                                   ("w3", "feature-I", "land")):
            row = {"stage": 3, "wo": wo, "feature": feature, "state": state, "reviewers": {"Kong": "pending"}}
            (team.dir / "reviews" / f"{wo}.json").write_text(json.dumps(row))
        a = SimpleNamespace(feature="feature-F", wo=["w1", "w2", "w3"])
        stderr = io.StringIO()
        with patch.dict(os.environ, CODETEAM_SESSION="Kong"), contextlib.redirect_stderr(stderr), \
                patch.object(subprocess, "run", side_effect=AssertionError("unexpected subprocess")):
            try:
                cl.cmd_finding(team, a)
            except SystemExit as exc:
                assert exc.code == 5
            else:
                raise AssertionError("wrong feature was accepted")
        text = stderr.getvalue()
        assert "feature feature-F has no work orders under review" in text
        assert "w1 is under review in feature feature-G" in text
        assert "w2 is under review in feature feature-H" in text
        assert "w3 is under review" not in text


if __name__ == "__main__":
    failed = 0
    for name, test in list(globals().items()):
        if name.startswith("test_") and callable(test):
            try:
                test()
                print(f"  PASS {name}")
            except (Exception, SystemExit) as exc:
                failed += 1
                print(f"  FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(1 if failed else 0)
