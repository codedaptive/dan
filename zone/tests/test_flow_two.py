"""Test build-queue port detection, including missing folders and packages created after a cache miss."""

from pathlib import Path
import runpy

import pytest


buildq = runpy.run_path(str(Path(__file__).with_name("buildq-pysetup.py")))["buildq"]
TREE = {"kits/K": "Package.swift", "kits/K/rust": "Cargo.toml", "crates/c": "Cargo.toml",
        "crates/c/tests/sync": None, "v2": None, "zone/tests": None}


def make(root, directory, manifest=None):
    (root / directory).mkdir(parents=True, exist_ok=True)
    if manifest:
        (root / directory / manifest).write_text("")


def port(buildq, root, directory):
    return buildq.job_port({"key": f"one {directory} owns=", "worktree": str(root)})


PORT_ROWS = {
    "swift-package-is-swift": ("kits/K", "swift"),
    "nested-rust-port-is-rust": ("kits/K/rust", "rust"),
    "crate-is-rust": ("crates/c", "rust"),
    "folder-inside-crate-is-rust": ("crates/c/tests/sync", "rust"),
    "python-folder-has-no-port": ("v2", None),
    "shell-test-folder-has-no-port": ("zone/tests", None),
    "missing-folder-keeps-old-answer": ("gone", "swift"),
}


@pytest.mark.parametrize("directory, expected", PORT_ROWS.values(), ids=PORT_ROWS)
def test_job_port(buildq, tmp_path, directory, expected):
    for folder, manifest in TREE.items():
        make(tmp_path, folder, manifest)
    assert port(buildq, tmp_path, directory) == expected


def test_non_zone_job_has_no_port(buildq, tmp_path):
    assert buildq.job_port({"key": "lane testing", "worktree": str(tmp_path)}) is None


# Each row: the folder "new" before (None: missing; "": a plain folder; else the manifest in it), the port then,
# the manifest written after, and the port asked again: a cached answer does not outlive the folder changing.
CHANGE_ROWS = {
    "missing-folder-then-rust-crate": (None, "swift", "Cargo.toml", "rust"),
    "missing-folder-then-plain-folder": (None, "swift", "", None),
    "plain-folder-then-swift-package": ("", None, "Package.swift", "swift"),
}


@pytest.mark.parametrize("before, first, after, second", CHANGE_ROWS.values(), ids=CHANGE_ROWS)
def test_job_port_after_the_folder_changes(buildq, tmp_path, before, first, after, second):
    if before is not None:
        make(tmp_path, "new", before)
    assert port(buildq, tmp_path, "new") == first
    make(tmp_path, "new", after)
    assert port(buildq, tmp_path, "new") == second
