"""Run a real watchdog pass with fake free-space reads and tmutil, checking disk outcomes and that no herdr or
codeteam2 command runs."""

import json
from pathlib import Path

import pytest


@pytest.mark.parametrize("value", ["~/q"], ids=["home"])
def test_sweep_queue_expands_home(watchdog, tmp_path, monkeypatch, value):
    wd, _ = watchdog
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("CODETEAM_QUEUE_DIR", value)
    (tmp_path / "q").mkdir()
    paths = []
    glob = Path.glob

    def recording_glob(path, pattern):
        paths.append((path, pattern))
        return glob(path, pattern)

    monkeypatch.setattr(Path, "glob", recording_glob)
    wd.sweep_queue()
    assert paths == [(tmp_path / "q", "*.json")]


@pytest.mark.parametrize(
    "free,unknown,raises",
    [(11.0, False, False), (None, True, False), (None, True, True)],
    ids=["low-disk", "unknown-disk", "free-read-raises"],
)
def test_check(free, unknown, raises, watchdog, disk_world, tmutil, commands, monkeypatch, capsys):
    wd, module = watchdog
    tree, state = disk_world

    def read_free(_path):
        if raises:
            raise OSError("osascript not found")
        return free

    monkeypatch.setattr(module("free_gb"), "disk_free_gib", read_free)
    wd.check()
    log = capsys.readouterr().out

    assert not (tree / "target").exists()
    assert (tree / "cargo-target").exists() is unknown
    if unknown:
        assert "free space unknown; the emergency and the floor are skipped" in log
        assert "disk (free unknown): removed" in log
        assert not tmutil.exists() or not tmutil.read_text()
    else:
        assert "listlocalsnapshotdates" in tmutil.read_text()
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
    assert json.loads(state.read_text()) == {}
