"""Withdraw keeps squash content when a zone moves onto a new main."""

import importlib.util
import os
from pathlib import Path

import pytest


pytestmark = [
    pytest.mark.skipif(
        os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
        reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
    ),
    pytest.mark.skipif(not Path("/opt/homebrew/bin/jj").is_file(), reason="jj is not installed"),
]

_spec = importlib.util.spec_from_file_location(
    "codeteam_jj_withdraw_sandbox",
    Path(__file__).resolve().parents[1] / "integration" / "test_codeteam_jj_real.py",
)
_real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real)
sandbox = _real.sandbox
jj_folders = _real.jj_folders


@pytest.mark.parametrize("later_work", [False, True], ids=["squash-tip", "later-descendant"])
def test_withdraw_keeps_work_when_zone_moves(sandbox, later_work):
    box = sandbox
    box.initialize()
    box.jj("bookmark", "create", "zone/test", "-r", "main")
    folder = box.root / "zone-folder"
    jj_folders.add_zone_folder(box.repo, folder, "zone-folder", "zone/test", ["zone"], config=box.config)
    (folder / "zone/src/widget.py").write_text("VALUE = 'squashed work'\n")
    _real._record(box, folder, "zone/test", "zone work")
    made = jj_folders.squash(box.repo, folder, "main", "zone/test", "zone squash", config=box.config)
    if later_work:
        (folder / "zone/deps/helper.py").write_text("HELPER = 'later work'\n")
        _real._record(box, folder, "zone/test", "later zone work")

    jj_folders.withdraw(box.repo, folder, "main", "zone/test", config=box.config)
    assert box.jj("log", "--no-graph", "-r", f"present({made.change_id})", "-T", "change_id", cwd=folder) == ""
    box.jj("new", "main", "-m", "other zone landed")
    (box.repo / "other/hidden.txt").write_text("other zone landed\n")
    box.jj("bookmark", "set", "main", "-r", "@")
    box.jj("new", "main")
    new_main = box.commit_id("main")

    moved = jj_folders.move_zones(box.repo, "main", {"zone/test": folder}, config=box.config)
    assert moved["zone/test"].status == "moved"
    tip = box.commit_id("zone/test", cwd=folder)
    assert box.git("show", f"{tip}:zone/src/widget.py") == "VALUE = 'squashed work'"
    if later_work:
        assert box.git("show", f"{tip}:zone/deps/helper.py") == "HELPER = 'later work'"
    assert box.commit_id(f"{new_main} & ::zone/test", cwd=folder) == new_main
