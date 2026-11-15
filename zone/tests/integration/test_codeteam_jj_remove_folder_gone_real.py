"""Zone integration test: real jj and Git within the zone (rule 11).

The missing-folder story is specified in v55-remove-folder-gone-handback.md:63-70.
"""

import importlib.util
import os
from pathlib import Path
import shutil
import subprocess

import pytest


pytestmark = [
    pytest.mark.skipif(
        os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
        reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
    ),
    pytest.mark.skipif(
        not Path("/opt/homebrew/bin/jj").is_file(),
        reason="real jj is not installed",
    ),
]

_spec = importlib.util.spec_from_file_location(
    "codeteam_jj_remove_folder_gone_real_sandbox",
    Path(__file__).resolve().parents[1] / "validation" / "test_codeteam_jj_real.py",
)
_real = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_real)
sandbox = _real.sandbox
jj_folders = _real.jj_folders


def test_remove_missing_request_preserves_zone_and_unrelated_missing_worktree(sandbox):
    box = sandbox
    box.initialize()
    zone = box.root / "zone-folder"
    request = box.root / "req-folder"
    sibling = box.root / "missing-sibling"
    jj_folders.add_zone_folder(
        box.repo, zone, "zone-folder", "zone-test", ["zone"], config=box.config,
    )
    jj_folders.add_request_folder(
        box.repo, zone, request, "req-folder", "zone-test", ["zone/src"],
        config=box.config,
    )
    box.git("worktree", "add", "--detach", str(sibling), "main")
    assert str(request) in box.worktrees()
    assert str(zone) in box.worktrees()
    assert str(sibling) in box.worktrees()
    assert "req-folder:" in box.jj("workspace", "list")
    assert "zone-folder:" in box.jj("workspace", "list")
    shutil.rmtree(request)
    shutil.rmtree(sibling)
    assert not request.exists()
    assert not sibling.exists()

    removed = subprocess.run(
        [_real.JJ, "--no-pager", "--color", "never", "--config", 'ui.editor="false"',
         "workspace", "remove", "req-folder"],
        cwd=zone, capture_output=True, text=True, stdin=subprocess.DEVNULL,
        timeout=_real.RUN_BOUND,
    )
    assert removed.returncode == 1
    assert "Cannot access workspace 'req-folder' directory" in removed.stderr

    assert jj_folders.remove_folder(zone, "req-folder", config=box.config) is None
    workspaces = box.jj("workspace", "list")
    worktrees = box.worktrees()
    assert "req-folder:" not in workspaces
    assert "zone-folder:" in workspaces
    assert str(request) not in worktrees
    assert str(zone) in worktrees
    assert str(sibling) in worktrees

    assert jj_folders.remove_folder(zone, "req-folder", config=box.config) is None
    assert box.jj("workspace", "list") == workspaces
    assert box.worktrees() == worktrees
