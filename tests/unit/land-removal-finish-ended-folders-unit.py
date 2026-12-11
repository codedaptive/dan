#!/opt/homebrew/bin/python3 -u
"""The hourly ended-folder pass reads request folders still at their base."""
import contextlib
from datetime import datetime, timezone
import importlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

setup = importlib.import_module("land-v55-setup")
os.environ["CODETEAM_QUEUE_DIR"] = str(Path(tempfile.mkdtemp(prefix="land-queue-")) / "queue")
cl = setup.load_entry("cl_finish_ended_folders_unit")

AT_BASE_CASES = (
    ("live process", 172800, "p4242\nfcwd\nn{tree}/nested\n", False,
     "kept work: a live process (pid 4242) works in {display_tree}\n"),
    ("not started", 600, "", False, ""),
    ("abandoned", 172800, "", True, None),
    ("process elsewhere", 172800, "p4242\nfcwd\nn{directory}\n", True, None),
    ("sibling prefix", 172800, "p4242\nfcwd\nn{tree}-2\n", True, None),
)


@pytest.mark.parametrize("name,cut_age,listing,removed,expected_output", AT_BASE_CASES,
                         ids=[case[0] for case in AT_BASE_CASES])
def test_finish_ended_folders_reads_at_base_folders(name, cut_age, listing, removed, expected_output) -> None:
    with tempfile.TemporaryDirectory(prefix="land-finish-team-") as tmp, \
            tempfile.TemporaryDirectory(prefix="land-finish-tree-") as tree_dir:
        directory, tree = Path(tmp), Path(tree_dir)
        (directory / "wo").mkdir()
        (tree / "nested").mkdir()
        record = directory / "wo" / "work.json"
        retired = directory / "wo" / "work.retired.json"
        rec = {"wo": "work", "zone": "land", "tree": str(tree), "workspace": "rwt-work",
               "bookmark": "zone-land", "cut": datetime.fromtimestamp(1700000000 - cut_age, timezone.utc).isoformat(),
               "base": "base", "v55": True}
        record.write_text(json.dumps(rec))
        team = SimpleNamespace(dir=directory, repo=directory, c=lambda key, default: default,
                               wo_file=lambda wo: directory / "wo" / f"{wo}.json")

        def git(repo, *args, **kwargs):
            if args[0] == "log":
                return SimpleNamespace(returncode=0, stdout="1699827200\n")
            assert args[0] in ("status", "rev-list"), args
            return SimpleNamespace(returncode=0, stdout="")

        def run(argv, **kwargs):
            assert argv[0] == "lsof", argv
            return SimpleNamespace(returncode=0, stdout=listing.format(tree=tree.resolve(), directory=directory.resolve()))

        output = io.StringIO()
        with patch.object(cl, "git", side_effect=git), patch.object(cl.subprocess, "run", side_effect=run), \
                patch.object(cl, "request_partners", return_value=[]), \
                patch.object(cl, "remove_request_tree") as remove, \
                patch.object(cl.time, "time", return_value=1700000000), contextlib.redirect_stdout(output):
            cl.finish_ended_folders(team)

        if expected_output is not None:
            assert output.getvalue() == expected_output.format(display_tree=tree)
        if removed:
            remove.assert_called_once()
            assert remove.call_args.args[0] is team
            assert all(remove.call_args.args[1][key] == value for key, value in rec.items())
            assert retired.is_file()
            assert json.loads(retired.read_text())["removed_by"] == "abandoned"
            assert not record.exists()
        else:
            remove.assert_not_called()
            assert not retired.exists()
            assert record.is_file()


if __name__ == "__main__":
    failed = 0
    for case in AT_BASE_CASES:
        label = f"test_finish_ended_folders_reads_at_base_folders[{case[0]}]"
        try:
            test_finish_ended_folders_reads_at_base_folders(*case)
            print(f"  PASS {label}")
        except Exception as exc:
            print(f"  FAIL {label}: {type(exc).__name__}: {exc}")
            failed += 1
    print(f"{failed} failed" if failed else "all passed")
    sys.exit(1 if failed else 0)
