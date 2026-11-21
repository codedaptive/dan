import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from conftest import integration_module
pytestmark = integration_module


def make_stub(tmp_path, monkeypatch, body):
    executable = tmp_path / "make"
    executable.write_text("#!/bin/sh\n" + body)
    executable.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ.get("PATH", ""))


def wait_for(predicate):
    deadline = time.monotonic() + 10
    while not predicate() and time.monotonic() < deadline:
        time.sleep(0.02)
    return predicate()


def test_start_zone_clean_argv_cwd_environment_and_detached(tmp_path, monkeypatch):
    from codeteam2.start_zone_clean import start_zone_clean
    tree, home = tmp_path / "tree with spaces", tmp_path / "home with spaces"
    record, release, finished = (tmp_path / name for name in ("record", "release", "finished"))
    tree.mkdir()
    for key, value in (("RECORD", record), ("RELEASE", release), ("FINISHED", finished), ("INHERITED_MARKER", "inherited")):
        monkeypatch.setenv(key, str(value))
    make_stub(tmp_path, monkeypatch, 'printf "%s\\n" "$@" "$PWD" "$MAKEFILES" "$CODETEAM_HOME" '
              '"$ZONE_CLEAN_KEEP_INDEX" "$INHERITED_MARKER" > "$RECORD"\n'
              'while [ ! -e "$RELEASE" ]; do sleep 0.05; done\n: > "$FINISHED"\n')
    try:
        assert start_zone_clean(tree, home) is True
        assert wait_for(record.exists)
        assert record.read_text().splitlines() == ["--no-print-directory", f"ZONE_ROOT={tree}", "zone-clean",
                                                  str(tree), str(home / "zone" / "zone.mk"), str(home), "1", "inherited"]
        assert not finished.exists()
    finally:
        release.touch()
        if record.exists():
            wait_for(finished.exists)


def test_start_zone_clean_missing_tree_does_not_run_make(tmp_path, monkeypatch):
    from codeteam2.start_zone_clean import start_zone_clean
    record = tmp_path / "record"
    monkeypatch.setenv("RECORD", str(record))
    make_stub(tmp_path, monkeypatch, ': > "$RECORD"\n')
    assert start_zone_clean(tmp_path / "missing", tmp_path / "home") is False
    assert not record.exists()
