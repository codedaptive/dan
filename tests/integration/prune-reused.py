#!/usr/bin/env python3
"""Pruning interface with real stale-copy selection, newest-write detection and filesystem effects."""

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import Mock

import pytest


def test_removes_old_copies_from_both_output_roots_and_counts_bytes(pruning):
    old_target, new_target = pruning.copies("target")
    old_cargo, new_cargo = pruning.copies("cargo-target")
    assert pruning.prune() == [f"pruned {pruning.tree}: 4 files in 2 old copies, 0 incremental folders, 10 bytes freed"]
    assert all(not os.path.lexists(path) for path in old_target + old_cargo)
    assert all(path.exists() for path in new_target + new_cargo)
    pruning.popen.assert_not_called()


def test_old_incremental_folder_is_trashed_but_recent_descendant_keeps_other(pruning):
    incremental = pruning.tree / "target" / "debug" / "incremental"
    old, recent = incremental / "old", incremental / "recent"
    for folder in (old, recent):
        (folder / "nested").mkdir(parents=True)
        (folder / "nested" / "object").write_bytes(b"1234")
        for path in (folder / "nested" / "object", folder / "nested", folder):
            os.utime(path, (pruning.OLD, pruning.OLD))
    os.utime(recent / "nested" / "object", (pruning.RECENT, pruning.RECENT))
    assert pruning.prune() == [f"pruned {pruning.tree}: 0 files in 0 old copies, 1 incremental folders, 4 bytes freed"]
    assert not os.path.lexists(old)
    assert recent.exists()
    pruning.popen.assert_called_once_with(
        ["sh", "-c", f"rm -rf '{pruning.root}/.trash'/*"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


@pytest.mark.parametrize("protection", ["queued", "manifest-held", "wildcard-held", "other-queue-missing"])
def test_protected_clone_is_untouched(pruning, protection):
    old, new = pruning.copies("target")
    if protection == "queued":
        pruning.queued.return_value = {os.path.realpath(pruning.tree)}
    elif protection == "manifest-held":
        pruning.held.return_value = {(os.path.realpath(pruning.manifest), "itest")}
    elif protection == "wildcard-held":
        pruning.held.return_value = {("*", "itest")}
    else:
        checkout = pruning.base / "other"
        pruning.runs.return_value = (checkout, checkout / "teams" / "demo.toml")
    assert pruning.prune() == []
    assert all(path.exists() for path in old + new)
    pruning.popen.assert_not_called()


def test_missing_queue_returns_without_reading_manifests(pruning):
    old, _ = pruning.copies("target")
    pruning.queue = pruning.base / "missing-queue"
    manifest = Mock(spec=Path)
    assert pruning.prune([manifest]) == []
    manifest.read_text.assert_not_called()
    pruning.queued.assert_not_called()
    pruning.runs.assert_not_called()
    pruning.clones.assert_not_called()
    assert all(path.exists() for path in old)
    pruning.popen.assert_not_called()


def test_no_manifests_returns_empty(pruning):
    assert pruning.prune([]) == []
    pruning.clones.assert_not_called()
    pruning.popen.assert_not_called()


def test_unreadable_manifest_is_skipped(pruning):
    assert pruning.prune([pruning.base / "missing.toml"]) == []
    pruning.clones.assert_not_called()
    pruning.popen.assert_not_called()


def test_dry_run_reports_counts_and_bytes_without_removing_or_spawning(pruning):
    old, new = pruning.copies("target")
    assert pruning.prune(dry_run=True) == [
        f"would prune {pruning.tree}: 2 files in 1 old copies, 0 incremental folders, 5 bytes"
    ]
    assert all(path.exists() for path in old + new)
    assert not (pruning.root / ".trash").exists()
    pruning.popen.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", *sys.argv[1:]]))
