# codechi:test zit
"""Disk work when the capacity measurement succeeds, fails or is unavailable."""
import json
from unittest.mock import patch

import pytest
from dan.buildq.watchdog.check import check
from dan.buildq.watchdog.sweep_queue import sweep_queue
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.testing.buildq import Snapshots


def test_sweep_queue_expands_home(ports):
    ports.env[env_name("CODETEAM_QUEUE_DIR")] = "~/q"
    ports.files.ensure_folder(ports.home / "q")
    with patch.object(ports.files, "glob", wraps=ports.files.glob) as paths:
        sweep_queue(ports)
    paths.assert_called_once_with(ports.home / "q", "*.json")


@pytest.mark.parametrize(
    "free,unknown,raises",
    [(11.0, False, False), (None, True, False), (None, True, True)],
    ids=["low-disk", "unknown-disk", "free-read-raises"],
)
def test_check(free, unknown, raises, ports, capsys):
    files = ports.files
    root = ports.home / "team-t"
    tree = root / "wo/A/one"
    files.ensure_folder(ports.root / "teams")
    files.ensure_folder(ports.root / "run/queue")
    for name in ("target", "cargo-target"):
        files.ensure_folder(tree / name)
        files.write_atomic(tree / name / "output", "build")
    files.ensure_folder(tree / ".git")
    files.write_atomic(tree / ".git/index", "")
    ports.git.init(str(tree))
    ports.git.commit(str(tree), "initial", allow_empty=True)
    files.write_atomic(ports.root / "teams/t.toml", f'worktree_root = "{root}"\n[env]\n{env_name("CODETEAM_CARGO_TARGET")} = "1"\n')
    ports.clock.sleep(7200)
    tmutil = Snapshots("")
    ports.proc.programs.update(tmutil=tmutil, sh=lambda call: (0, Result(0)))
    def read_free(_path, *, proc):
        if raises:
            raise OSError("osascript not found")
        return free
    ports.rules.free_gib = read_free
    check(ports)
    commands = [p.invocation.argv for p in ports.proc.processes.values()]
    state = ports.root / "run/watchdog.json"
    log = capsys.readouterr().out

    assert not files.exists(tree / "target")
    assert files.exists(tree / "cargo-target") is unknown
    if unknown:
        assert "free space unknown; the emergency and the floor are skipped" in log
        assert "disk (free unknown): removed" in log
        assert not tmutil.calls
    else:
        assert ["tmutil", "listlocalsnapshotdates", "/"] in tmutil.calls
        assert "disk (12 GB free): removed" in log
        assert "unknown" not in log
    assert "AssertionError" not in log
    failures = [line for line in log.splitlines() if " failed:" in line]
    if raises:
        assert len(failures) == 1
        assert "free_gb failed: OSError: osascript not found" in failures[0]
    else:
        assert failures == []
    assert not [argv for argv in commands if any("herdr" in str(arg) or "codeteam2" in str(arg) for arg in argv)]
    assert json.loads(files.read_text(state)) == {}
