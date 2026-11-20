#!/opt/homebrew/bin/python3 -u
"""Land replaces a work order's fixes; wo-tag remains additive and tag_wo checks every id before it changes the record or the feature."""
import contextlib
import importlib.machinery
import importlib.util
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
                           save_wo=Mock(), repo=path, integration="integration")


@contextlib.contextmanager
def dependencies():
    with contextlib.ExitStack() as stack:
        stack.enter_context(patch.object(cl, "find_finding", side_effect=lambda team, fid: fid in {"f#6", "f#7"}))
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


def test_wo_tag_adds_slow_fixes():
    rec = {"slow_fixes": ["slow#1"]}
    with dependencies():
        cl.tag_wo(team_at(Path("/unused")), rec, None, ["slow#2"])
    assert rec["slow_fixes"] == ["slow#1", "slow#2"]


def assert_invalid_is_atomic(path, ids):
    team = team_at(Path("/unused"))
    rec = {"fixes": ["f#6"], "slow_fixes": ["slow#1"]}
    with dependencies() as saved:
        try:
            if path == "land":
                land(team, rec, ids, "feature1")
            else:
                cl.tag_wo(team, rec, "feature1", ids)
        except SystemExit:
            pass
        else:
            raise AssertionError("invalid fix was accepted")
        assert (rec.get("fixes"), rec.get("slow_fixes"), rec.get("feature"), saved.call_count) == (
            ["f#6"], ["slow#1"], None, 0)


def test_land_unknown_finding_is_atomic():
    assert_invalid_is_atomic("land", ["slow#2", "f#9"])


def test_land_closed_slow_is_atomic():
    assert_invalid_is_atomic("land", ["f#7", "slow#3"])


def test_wo_tag_unknown_finding_is_atomic():
    assert_invalid_is_atomic("tag", ["slow#2", "f#9"])


def test_wo_tag_closed_slow_is_atomic():
    assert_invalid_is_atomic("tag", ["f#7", "slow#3"])


def test_land_with_partners_replaces_each_members_fixes():
    team = team_at(Path("/unused"))
    recs = [{"wo": "w1", "fixes": ["f#6"]}, {"wo": "w2", "fixes": ["f#6", "f#7"]}]
    args = SimpleNamespace(feature=None, fixes=["f#7"])
    with dependencies():
        for rec in recs:
            cl.queue_notices(team, rec, args)
    assert [rec["fixes"] for rec in recs] == [["f#7"], ["f#7"]]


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
