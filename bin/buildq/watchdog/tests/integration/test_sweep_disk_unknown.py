"""Unknown free space leaves real scratch landing targets, idle for two hours, intact and starts no subprocess."""

import os
import time

import pytest


@pytest.mark.parametrize("free", [None], ids=["unknown"])
def test_sweep_disk(free, watchdog, tmp_path, commands, capsys):
    wd, _ = watchdog
    teams, queue, root = (tmp_path / name for name in ("teams", "queue", "team-t"))
    teams.mkdir()
    queue.mkdir()
    (teams / "t.toml").write_text(f'worktree_root = "{root}"\n[land]\nenabled = true\n')
    for kind in ("itest", "validate"):
        (root / "land" / kind / "target" / "debug").mkdir(parents=True)
    land = root / "land"
    old = time.time() - 7200
    for path in [land, *land.rglob("*")]:
        os.utime(path, (old, old))

    lines = wd.sweep_disk(teams, queue, min_gb=150, idle_s=1800, free=lambda: free,
                          land_min_gb=53.7, devlop=tmp_path / "none")

    assert lines == []
    assert "disk: free space unknown; skipped" in capsys.readouterr().out
    assert (root / "land" / "itest" / "target").is_dir()
    assert (root / "land" / "validate" / "target").is_dir()
    assert commands == []
