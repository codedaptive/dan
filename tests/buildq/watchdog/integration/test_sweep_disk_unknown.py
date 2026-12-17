# codechi:test zit
"""Unknown free space leaves simulated landing targets, idle for two hours, intact and starts no subprocess."""
import pytest
from dan.buildq.watchdog.sweep_disk import sweep_disk


@pytest.mark.parametrize("free", [None], ids=["unknown"])
def test_sweep_disk(free, ports, tmp_path, capsys):
    teams, queue, root = (tmp_path / name for name in ("teams", "queue", "team-t"))
    ports.files.ensure_folder(teams)
    ports.files.ensure_folder(queue)
    ports.files.write_atomic(teams / "t.toml", f'worktree_root = "{root}"\n[land]\nenabled = true\n')
    for kind in ("itest", "validate"):
        ports.files.ensure_folder(root / "land" / kind / "target" / "debug")
    land = root / "land"
    ports.clock.sleep(7200)

    lines = sweep_disk(ports, teams, queue, min_gb=150, idle_s=1800, free=lambda: free,
                          land_min_gb=53.7, devlop=tmp_path / "none")

    assert lines == []
    assert "disk: free space unknown; skipped" in capsys.readouterr().out
    assert (ports.files.exists(root / "land" / "itest" / "target") and ports.files.info(root / "land" / "itest" / "target").is_dir)
    assert (ports.files.exists(root / "land" / "validate" / "target") and ports.files.info(root / "land" / "validate" / "target").is_dir)
    assert not ports.proc.processes
