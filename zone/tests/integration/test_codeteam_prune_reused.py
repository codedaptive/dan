"""Live landing holds protect reused clones by manifest stem."""
import os
from unittest.mock import Mock

import pytest

from codeteam_prune_reused import prune_reused_trees


@pytest.mark.parametrize(
    "hold, kind, elsewhere, kept",
    [
        pytest.param("x", "validate", False, True, id="placed-copy-same-stem"),
        pytest.param("y", "validate", False, False, id="other-team"),
        pytest.param("*", "validate", False, True, id="wildcard"),
        pytest.param("elsewhere", "validate", True, True, id="runs-from"),
        pytest.param(None, "validate", False, False, id="no-hold"),
        pytest.param("x", "itest", False, False, id="different-kind"),
    ],
)
def test_prune_reused_trees(tmp_path, hold, kind, elsewhere, kept):
    root = tmp_path / "devlop" / "team-x"
    manifest = root / "team" / "manifest" / "x.toml"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(f'worktree_root = "{root}"\n[land]\n')
    queue = tmp_path / "run" / "queue"
    queue.mkdir(parents=True)
    other = tmp_path / "other"
    if elsewhere:
        (other / "run" / "queue").mkdir(parents=True)
    tree = root / "land" / kind
    stale = tree / "target" / "debug" / "incremental" / "old"
    stale.mkdir(parents=True)
    (stale / "artifact").write_text("old")
    now = 1704067200
    os.utime(stale / "artifact", (now - 90000, now - 90000))
    os.utime(stale, (now - 90000, now - 90000))
    hold_path = other / "teams" / "z.toml" if hold == "elsewhere" else tmp_path / "teams" / f"{hold}.toml"
    held = set() if hold is None else {("*" if hold == "*" else os.path.realpath(hold_path), "validate")}

    lines = prune_reused_trees(
        [manifest], queue, lambda q: set(),
        lambda team: (other, other / "teams" / "z.toml") if elsewhere else None,
        lambda cfg, root: {kind: tree}, lambda stages: held, now=now, popen=Mock(),
    )

    expected = [] if kept else [f"pruned {tree}: 0 files in 0 old copies, 1 incremental folders, 3 bytes freed"]
    assert lines == expected
    assert stale.exists() is kept


def test_prune_reused_trees_home_queue(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    root = tmp_path / "devlop" / "team-x"
    manifest = root / "team" / "manifest" / "x.toml"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(f'worktree_root = "{root}"\n[land]\n')
    (tmp_path / "run" / "queue").mkdir(parents=True)
    tree = root / "land" / "validate"
    stale = tree / "target" / "debug" / "incremental" / "old"
    stale.mkdir(parents=True)
    (stale / "artifact").write_text("old")
    now = 1704067200
    os.utime(stale / "artifact", (now - 90000, now - 90000))
    os.utime(stale, (now - 90000, now - 90000))

    lines = prune_reused_trees([manifest], "~/run/queue", lambda q: set(), lambda team: None,
                               lambda cfg, root: {"validate": tree}, lambda stages: set(), now=now, popen=Mock())

    assert lines == [f"pruned {tree}: 0 files in 0 old copies, 1 incremental folders, 3 bytes freed"]
