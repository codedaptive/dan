# codechi:test zit
"""Test build-queue ports for package folders, plain folders, repo keys, other keys and folder changes."""

import pytest

from dan.buildq.job_port import job_port
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles


TREE = {"kits/K": "Package.swift", "kits/K/rust": "Cargo.toml", "crates/c": "Cargo.toml",
        "crates/c/tests/sync": None, "v2": None, "zone/tests": None}


@pytest.fixture
def files(tmp_path):
    return FakeFiles(tmp_path, clock=FakeClock())


def make(files, root, directory, manifest=None):
    files.ensure_folder(root / directory)
    if manifest:
        files.write_text(root / directory / manifest, "")


def port(files, root, directory, cache):
    return job_port({"key": f"one {directory} owns=", "worktree": str(root)}, files=files, cache=cache)


PORT_ROWS = {
    "swift-package-is-swift": ("kits/K", "swift"),
    "nested-rust-port-is-rust": ("kits/K/rust", "rust"),
    "crate-is-rust": ("crates/c", "rust"),
    "folder-inside-crate-is-rust": ("crates/c/tests/sync", "rust"),
    "dot-slash-folder-is-its-folder": ("./v2", "v2"),
    "trailing-slash-folder-is-its-folder": ("v2/", "v2"),
    "shell-test-folder-is-its-folder": ("zone/tests", "zone/tests"),
    "missing-folder-keeps-old-answer": ("gone", "swift"),
}


@pytest.mark.parametrize("directory, expected", PORT_ROWS.values(), ids=PORT_ROWS)
def test_job_port(files, tmp_path, directory, expected):
    for folder, manifest in TREE.items():
        make(files, tmp_path, folder, manifest)
    assert port(files, tmp_path, directory, {}) == expected


@pytest.mark.parametrize("job, expected", [
    pytest.param({"key": "lane testing"}, "lane tests", id="lane-testing"),
    pytest.param({"key": "validate tests/integration test-group=integration"}, "*", id="validate-is-whole-tree"),
    pytest.param({}, "*", id="missing-key-is-whole-tree"),
    pytest.param({"key": "slot cargo"}, "slot cargo", id="slot-is-its-key"),
])
def test_non_zone_job_port(files, tmp_path, job, expected):
    assert job_port({"worktree": str(tmp_path), **job}, files=files, cache={}) == expected


def test_repo_job_port(files, tmp_path):
    for folder, manifest in TREE.items():
        make(files, tmp_path, folder, manifest)
    assert job_port({"key": "repo zone/tests test-group=integration", "worktree": str(tmp_path)}, files=files, cache={}) == "zone/tests"


# Each row: the folder "new" before (None: missing; "": a plain folder; else the manifest in it), the port then,
# the manifest written after, and the port asked again: a missing or plain folder is not cached, so a manifest written later changes its port.
CHANGE_ROWS = {
    "missing-folder-then-rust-crate": (None, "swift", "Cargo.toml", "rust"),
    "plain-folder-then-swift-package": ("", "new", "Package.swift", "swift"),
}


@pytest.mark.parametrize("before, first, after, second", CHANGE_ROWS.values(), ids=CHANGE_ROWS)
def test_job_port_after_the_folder_changes(files, tmp_path, before, first, after, second):
    cache = {}
    if before is not None:
        make(files, tmp_path, "new", before)
    assert port(files, tmp_path, "new", cache) == first
    make(files, tmp_path, "new", after)
    assert port(files, tmp_path, "new", cache) == second
