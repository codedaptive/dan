"""The request-folder widen hook on a git request folder: the team manifest's [land] history decides whether it runs."""
import os
import posixpath
from pathlib import Path

import pytest

import codeteam_jj_widen_request as widen

LAND = str(Path(posixpath.normpath(widen.__file__)).parents[1] / "bin" / "codeteam-land")

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("history, git_kind, should_run", [
    ("mr", "touch", True), ("mr", "mkdir", True), ("jj", "touch", False),
])
def test_git_request_folder_history(tmp_path, monkeypatch, finished, history, git_kind, should_run):
    monkeypatch.setattr(widen, "Path", Path)
    root = tmp_path / "request-42"
    root.mkdir()
    getattr(root / ".git", git_kind)()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'[land]\nhistory = "{history}"\n')
    environ = {"CODETEAM_MANIFEST": str(manifest)}
    calls = []

    def run(argv, **kwargs):
        calls.append((argv, kwargs))
        return finished()

    widen.jj_widen_request(root, environ, run=run)
    assert calls == ([([LAND, str(manifest), "folder-widen", "request-42", "--tree", str(root)],
                       {"capture_output": True, "text": True, "timeout": 60, "env": environ})] if should_run else [])
