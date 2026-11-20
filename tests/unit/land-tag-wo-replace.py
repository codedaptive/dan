#!/opt/homebrew/bin/python3 -u
"""Land replaces a work order's fixes; wo-tag remains additive and tag_wo checks every id before it changes the record or the feature."""
import contextlib
import importlib.machinery
import importlib.util
import io
import os
import subprocess
import sys
import traceback
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.dont_write_bytecode = True
loader = importlib.machinery.SourceFileLoader(
    "cl_tag_wo_replace", os.environ.get("CODETEAM_LAND", str(ROOT / "bin" / "codeteam-land")))
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def team_at(path):
    return SimpleNamespace(dir=path, manifest="team.toml", zones={"cli": ["bin"]},
                           m={"assistants": [{"name": "Designer", "role": "designer"}]},
                           c=lambda key, default: "Orchestrator", notify=Mock(), log=Mock(),
                           save_wo=Mock(), wo=Mock(), repo=path, integration="integration")


@contextlib.contextmanager
def dependencies(closed_f9=False):
    with contextlib.ExitStack() as stack:
        findings = {"f#6": {"id": "f#6", "state": "open"}, "f#7": {"id": "f#7", "state": "open"},
                    "f#8": {"id": "f#8", "state": "closed"}}
        if closed_f9:
            findings["f#9"] = {"id": "f#9", "state": "closed"}
        stack.enter_context(patch.object(cl, "find_finding", side_effect=lambda team, fid: findings.get(fid)))
        stack.enter_context(patch.object(cl, "load_slow_tests", return_value=[
            {"id": "slow#1", "state": "open"}, {"id": "slow#2", "state": "open"},
            {"id": "slow#3", "state": "closed"}]))
        stack.enter_context(patch.object(cl, "load_feature", return_value={"feature": "feature1", "tagged": False}))
        saved = stack.enter_context(patch.object(cl, "save_feature"))
        stack.enter_context(patch.object(cl, "Lock", return_value=contextlib.nullcontext()))
        stack.enter_context(patch.object(cl, "interface_changes", return_value={}))
        stack.enter_context(patch.object(cl, "api_delta", return_value={}))
        yield saved


def land(team, rec, fixes, feature=None):
    cl.queue_notices(team, rec, SimpleNamespace(feature=feature, fixes=fixes))


def test_land_replaces_findings():
    rec = {"fixes": ["f#6", "f#7"]}
    with dependencies():
        land(team_at(Path("/unused")), rec, ["f#7"])
    assert rec["fixes"] == ["f#7"]


def test_land_replaces_slow_fixes():
    rec = {"slow_fixes": ["slow#1", "slow#2"]}
    with dependencies():
        land(team_at(Path("/unused")), rec, ["slow#2"])
    assert rec["slow_fixes"] == ["slow#2"]


def test_land_only_slow_removes_findings_key():
    rec = {"fixes": ["f#6"], "slow_fixes": ["slow#1"]}
    with dependencies():
        land(team_at(Path("/unused")), rec, ["slow#2"])
    assert "fixes" not in rec
    assert rec["slow_fixes"] == ["slow#2"]


def test_land_only_findings_removes_slow_key():
    rec = {"fixes": ["f#6"], "slow_fixes": ["slow#1"]}
    with dependencies():
        land(team_at(Path("/unused")), rec, ["f#7"])
    assert "slow_fixes" not in rec
    assert rec["fixes"] == ["f#7"]


def test_land_none_preserves_both_lists():
    rec = {"fixes": ["f#7", "f#6"], "slow_fixes": ["slow#2", "slow#1"]}
    with dependencies():
        land(team_at(Path("/unused")), rec, None)
    assert (rec["fixes"], rec["slow_fixes"]) == (["f#7", "f#6"], ["slow#2", "slow#1"])


def test_land_empty_preserves_both_lists():
    rec = {"fixes": ["f#7", "f#6"], "slow_fixes": ["slow#2", "slow#1"]}
    with dependencies():
        land(team_at(Path("/unused")), rec, [])
    assert (rec["fixes"], rec["slow_fixes"]) == (["f#7", "f#6"], ["slow#2", "slow#1"])


def test_wo_tag_adds_findings():
    rec = {"fixes": ["f#6"]}
    with dependencies():
        cl.tag_wo(team_at(Path("/unused")), rec, None, ["f#7"])
    assert rec["fixes"] == ["f#6", "f#7"]


def test_wo_tag_adds_without_duplicates():
    rec = {"fixes": ["f#6"]}
    with dependencies():
        cl.tag_wo(team_at(Path("/unused")), rec, None, ["f#7", "f#7"])
    assert rec["fixes"] == ["f#6", "f#7"]


def test_wo_tag_readds_existing_finding():
    rec = {"fixes": ["f#6"]}
    with dependencies():
        cl.tag_wo(team_at(Path("/unused")), rec, None, ["f#6", "f#7"])
    assert rec["fixes"] == ["f#6", "f#7"]


def test_wo_tag_adds_slow_fixes():
    rec = {"slow_fixes": ["slow#1"]}
    with dependencies():
        cl.tag_wo(team_at(Path("/unused")), rec, None, ["slow#2"])
    assert rec["slow_fixes"] == ["slow#1", "slow#2"]


def assert_bad_id_leaves_tag_unchanged(path, ids, message):
    team = team_at(Path("/unused"))
    rec = {"fixes": ["f#6"], "slow_fixes": ["slow#1"]}
    stderr = io.StringIO()
    with dependencies() as saved, contextlib.redirect_stderr(stderr):
        try:
            if path == "land":
                land(team, rec, ids, "feature1")
            else:
                cl.tag_wo(team, rec, "feature1", ids)
        except SystemExit as exc:
            assert exc.code == 5
        else:
            raise AssertionError("invalid fix was accepted")
        assert stderr.getvalue() == message
        assert (rec.get("fixes"), rec.get("slow_fixes"), "feature" in rec, saved.call_count) == (
            ["f#6"], ["slow#1"], False, 0)


def test_land_unknown_finding_is_atomic():
    assert_bad_id_leaves_tag_unchanged("land", ["slow#2", "f#9"],
                                       "--fixes f#9: no open finding f#9 (codeteam-land team.toml findings --open)\n")


def test_land_closed_slow_is_atomic():
    assert_bad_id_leaves_tag_unchanged("land", ["f#7", "slow#3"],
                                       "--fixes slow#3: no open slow-tests follow-up slow#3 (/unused/slow-tests.json)\n")


def test_wo_tag_unknown_finding_is_atomic():
    assert_bad_id_leaves_tag_unchanged("tag", ["slow#2", "f#9"],
                                       "--fixes f#9: no open finding f#9 (codeteam-land team.toml findings --open)\n")


def test_wo_tag_closed_slow_is_atomic():
    assert_bad_id_leaves_tag_unchanged("tag", ["f#7", "slow#3"],
                                       "--fixes slow#3: no open slow-tests follow-up slow#3 (/unused/slow-tests.json)\n")


def test_land_closed_finding_is_atomic():
    assert_bad_id_leaves_tag_unchanged("land", ["slow#2", "f#8"],
                                       "--fixes f#8: no open finding f#8 (codeteam-land team.toml findings --open)\n")


def test_wo_tag_closed_finding_is_atomic():
    assert_bad_id_leaves_tag_unchanged("tag", ["slow#2", "f#8"],
                                       "--fixes f#8: no open finding f#8 (codeteam-land team.toml findings --open)\n")


def test_land_with_partners_replaces_each_members_fixes():
    team = team_at(Path("/unused"))
    recs = [{"wo": "w1", "fixes": ["f#6"], "slow_fixes": ["slow#1"]},
            {"wo": "w2", "fixes": ["f#6", "f#7"], "slow_fixes": ["slow#1", "slow#2"]}]
    args = SimpleNamespace(feature=None, fixes=["f#7"])
    with dependencies(), patch.object(cl, "set_label", return_value=False):
        cl.stamp_members(team, args, [(recs[0], None), (recs[1], None)],
                         ["w1", "w2"], ["cli"], ["cli"], None, 1.0)
    assert [rec["fixes"] for rec in recs] == [["f#7"], ["f#7"]]
    assert ["slow_fixes" in rec for rec in recs] == [False, False]


def assert_cmd_land_refuses_before_admission(ids, message, closed_f9=False):
    team = team_at(Path("/unused"))
    args = SimpleNamespace(wo="w", with_=None, untested=False, fixes=ids)
    stderr = io.StringIO()
    with dependencies(closed_f9=closed_f9), contextlib.redirect_stderr(stderr), \
            patch.object(cl, "v54_unmoved", return_value=False), \
            patch.object(cl, "term_handlers", return_value=contextlib.nullcontext()), \
            patch.object(cl, "stage_admit", return_value=contextlib.nullcontext()) as admit, \
            patch.object(cl, "check_and_queue") as check:
        try:
            cl.cmd_land(team, args)
        except SystemExit as exc:
            assert exc.code == 5
        else:
            raise AssertionError("cmd_land accepted an invalid finding")
        assert stderr.getvalue() == message
        admit.assert_not_called()
        check.assert_not_called()
        team.notify.assert_not_called()
        team.save_wo.assert_not_called()
        team.wo.assert_not_called()


def test_cmd_land_refuses_unknown_finding_before_admission():
    assert_cmd_land_refuses_before_admission(
        ["f#9"], "--fixes f#9: no open finding f#9 (codeteam-land team.toml findings --open)\n")


def test_cmd_land_refuses_closed_finding_before_admission():
    assert_cmd_land_refuses_before_admission(
        ["f#8"], "--fixes f#8: no open finding f#8 (codeteam-land team.toml findings --open)\n")


def test_cmd_land_refuses_unknown_finding_after_open_finding():
    assert_cmd_land_refuses_before_admission(
        ["f#6", "f#9"], "--fixes f#9: no open finding f#9 (codeteam-land team.toml findings --open)\n")


def test_cmd_land_refuses_closed_finding_after_open_finding():
    assert_cmd_land_refuses_before_admission(
        ["f#6", "f#9"], "--fixes f#9: no open finding f#9 (codeteam-land team.toml findings --open)\n",
        closed_f9=True)


def test_cmd_land_without_fixes_attribute_proceeds():
    team = team_at(Path("/unused"))
    args = SimpleNamespace(wo="w", with_=None, untested=False)
    with dependencies(), patch.object(cl, "v54_unmoved", return_value=False), \
            patch.object(cl, "term_handlers", return_value=contextlib.nullcontext()), \
            patch.object(cl, "stage_admit", return_value=contextlib.nullcontext()), \
            patch.object(cl, "check_and_queue") as check:
        cl.cmd_land(team, args)
    check.assert_called_once_with(team, args, ["w"])


if __name__ == "__main__":
    failed = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"PASS {name}")
            except Exception:
                failed += 1
                print(f"FAIL {name}")
                traceback.print_exc(file=sys.stdout)
    print(f"{failed} failed" if failed else "all passed")
    raise SystemExit(1 if failed else 0)
