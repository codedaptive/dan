#!/opt/homebrew/bin/python3 -u
"""Landing and revert messages omit commit IDs."""
import importlib.machinery
import importlib.util
import json
import re
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("message_test_setup", str(ROOT / "tests/unit/land-v54.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
setup = importlib.util.module_from_spec(spec)
loader.exec_module(setup)
cl = setup.cl


def test_landing_merge_body_contains_subjects_only():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        calls = []
        def git(repo, *args, **kwargs):
            calls.append(args)
            return SimpleNamespace(returncode=0, stdout="tree\n" if args[0] == "merge-tree" else "commit\n", stderr="")
        def out(repo, *args):
            if args[1] == "--format=%s":
                return "one\ntwo"
            if args[1] == "--format=%h %s":
                return "abc1234 one\ndef5678 two"
            raise AssertionError(args)
        with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", side_effect=out):
            assert cl.merge_landing_member(team, "base", "old", {"wo": "wo-x", "zone": "a"}, "tip") == ("commit", [])
        commit = next(args for args in calls if args[0] == "commit-tree")
        message = commit[commit.index("-m") + 1]
        assert message == cl.landing_message("wo-x", "a", "one\ntwo")
        assert not re.search(r"[0-9a-f]{7,}", message)


def test_revert_message_names_work_order_not_commit_id():
    with tempfile.TemporaryDirectory() as tmp:
        team = setup.team_at(Path(tmp))
        h = "0123456789abcdef0123456789abcdef01234567"
        (team.dir / "landed.log").write_text(json.dumps({"wos": ["wo-x"], "hash": h, "zone": "a"}) + "\n")
        calls = []
        def git(repo, *args, **kwargs):
            calls.append(args)
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        def out(repo, *args):
            if args[0] == "rev-list":
                return h + " parent"
            if args == ("log", "-1", "--format=%B"):
                return 'Revert "wo-x (a)"\n\nThis reverts commit 0123456789abcdef0123456789abcdef01234567.\n'
            raise AssertionError(args)
        def cut(team, zone, wo):
            team.save_wo({"wo": wo, "tree": str(team.root / wo)})
        with patch.object(cl, "git", side_effect=git), patch.object(cl, "out", side_effect=out), \
                patch.object(cl, "wo_cut_git", side_effect=cut), patch.object(cl, "cmd_land"):
            cl.cmd_revert(team, SimpleNamespace(wo="wo-x"))
        amend = next(args for args in calls if args[:2] == ("commit", "--amend"))
        message = amend[amend.index("-m") + 1]
        assert message == 'Revert "wo-x (a)"\n\nThis reverts wo-x.\n\n' + cl.MADE_BY
        assert not re.search(r"[0-9a-f]{7,}", message)


if __name__ == "__main__":
    failed = 0
    for name, test in list(globals().items()):
        if name.startswith("test_") and callable(test):
            try:
                test()
                print(f"PASS {name}")
            except Exception as exc:
                failed += 1
                print(f"FAIL {name}: {type(exc).__name__}: {exc}")
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(bool(failed))
