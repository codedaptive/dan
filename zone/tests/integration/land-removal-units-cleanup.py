#!/opt/homebrew/bin/python3 -u
"""Landing consumes its queue entry before a failed worktree and branch cleanup, and still finishes."""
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

# Restart markers and stage admissions live beside the queue; keep them out of the checkout.
os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")

HOME = Path(__file__).resolve().parents[3]
loader = importlib.machinery.SourceFileLoader("cl_removal_units_unit", str(HOME / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader("cl_removal_units_unit", loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

# These isolated stage fixtures represent teams that have already moved over.
cl.v54_unmoved = Mock(return_value=False)


def test_landing_consumes_entry_before_failed_cleanup_and_finishes() -> None:
    with tempfile.TemporaryDirectory(prefix="land-cleanup-unit-") as tmp:
        directory = Path(tmp)
        entry_path = directory / "entry.json"
        entry_path.write_text(json.dumps({"wo": "work", "tip": "checked-tip", "base": "base", "zones": ["A"], "review": "land"}))
        record_path = directory / "work.json"
        record_path.write_text("{}")
        rec = {"wo": "work", "zone": "A", "tree": "tree", "branch": "wo/A/work"}
        team = SimpleNamespace(repo=Path("repo"), dir=directory, integration="integration", landing="landing", lab=False, zones={"A": ["A"]}, v55=False,
                               wo=lambda wo: rec, wo_file=lambda wo: record_path, save_wo=Mock(), log=Mock(),
                               c=lambda key, default: default)
        calls = []

        def git(repo, *args, **kwargs):
            calls.append(args)
            if args[0] == "merge-tree":
                return SimpleNamespace(returncode=0, stdout="merged-tree\n")
            if args[0] == "commit-tree":
                return SimpleNamespace(returncode=0, stdout="landed-merge\n")
            assert not entry_path.exists(), "a moved integration must consume its entry before cleanup"
            if args[0] == "worktree" or args[:2] == ("update-ref", "-d"):
                assert kwargs == {"check": False}
                return SimpleNamespace(returncode=1, stdout="", stderr="cleanup refused")
            return SimpleNamespace(returncode=0)

        def move(team, tip, old):
            assert entry_path.exists()
            assert (tip, old) == ("landed-merge", "old-landing")
            return True

        with patch.object(cl, "integration_holders", return_value=[]), \
                patch.object(cl, "lane_branch_head", return_value="checked-tip"), \
                patch.object(cl, "out", side_effect=["old-landing", "own commits"]), \
                patch.object(cl, "git", side_effect=git), patch.object(cl, "move_landing", side_effect=move), \
                patch.object(cl, "intervening_landings", return_value=[]), \
                patch.object(cl, "landing_bookkeeping") as bookkeeping, \
                patch.object(cl, "now", return_value="landed-time"), contextlib.redirect_stdout(io.StringIO()):
            assert cl.land_entry(team, entry_path) == 0
        assert not entry_path.exists()
        assert record_path.with_suffix(".landed.json").exists()
        assert rec["landed_commit"] == "landed-merge"
        assert calls[-2:] == [("update-ref", "-d", "refs/heads/wo/A/work", "checked-tip"),
                              ("worktree", "remove", "--force", "tree")]
        rows = [call.args[0] for call in team.log.call_args_list]
        assert rows[:2] == [
            {"time": "landed-time", "wos": ["work"], "cleanup_error": "worktree remove --force tree", "detail": "cleanup refused"},
            {"time": "landed-time", "wos": ["work"], "cleanup_error": "update-ref -d refs/heads/wo/A/work checked-tip", "detail": "cleanup refused"}]
        assert rows[2]["hash"] == "landed-merge"
        bookkeeping.assert_called_once_with(team, [rec], [rows[2]])


if __name__ == "__main__":
    failed = 0
    for test in (test_landing_consumes_entry_before_failed_cleanup_and_finishes,):
        if len(sys.argv) > 1 and test.__name__ not in sys.argv[1:]:
            continue
        try:
            test()
            print(f"  PASS {test.__name__}")
        except Exception as exc:
            print(f"  FAIL {test.__name__}: {type(exc).__name__}: {exc}")
            failed += 1
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(1 if failed else 0)
