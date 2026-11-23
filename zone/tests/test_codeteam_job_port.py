"""Test build-queue ports for package folders, plain folders, other keys and folder changes."""

import pytest

from codeteam_job_port import job_port


TREE = {"kits/K": "Package.swift", "kits/K/rust": "Cargo.toml", "crates/c": "Cargo.toml",
        "crates/c/tests/sync": None, "v2": None, "zone/tests": None}


def make(root, directory, manifest=None):
    (root / directory).mkdir(parents=True, exist_ok=True)
    if manifest:
        (root / directory / manifest).write_text("")


def port(root, directory):
    return job_port({"key": f"one {directory} owns=", "worktree": str(root)})


PORT_ROWS = {
    "swift-package-is-swift": ("kits/K", "swift"),
    "nested-rust-port-is-rust": ("kits/K/rust", "rust"),
    "crate-is-rust": ("crates/c", "rust"),
    "folder-inside-crate-is-rust": ("crates/c/tests/sync", "rust"),
    "python-folder-is-its-folder": ("v2", "v2"),
    "dot-slash-folder-is-its-folder": ("./v2", "v2"),
    "trailing-slash-folder-is-its-folder": ("v2/", "v2"),
    "shell-test-folder-is-its-folder": ("zone/tests", "zone/tests"),
    "missing-folder-keeps-old-answer": ("gone", "swift"),
}


@pytest.mark.parametrize("directory, expected", PORT_ROWS.values(), ids=PORT_ROWS)
def test_job_port(tmp_path, directory, expected):
    for folder, manifest in TREE.items():
        make(tmp_path, folder, manifest)
    assert port(tmp_path, directory) == expected


@pytest.mark.parametrize("job, expected", [
    pytest.param({"key": "lane testing"}, "lane tests", id="lane-testing"),
    pytest.param({"key": "lane runtime"}, "lane tests", id="lane-runtime"),
    pytest.param({"key": "lane runtime test-group=integration"}, "lane tests", id="lane-integration"),
    pytest.param({"key": "lane runtime test-group=integration rits"}, "lane tests", id="lane-integration-rits"),
    pytest.param({"key": "validate tests/integration test-group=integration"}, "*", id="validate-is-whole-tree"),
    pytest.param({}, "*", id="missing-key-is-whole-tree"),
    pytest.param({"key": "slot cargo"}, "slot cargo", id="slot-is-its-key"),
])
def test_non_zone_job_port(tmp_path, job, expected):
    assert job_port({"worktree": str(tmp_path), **job}) == expected


@pytest.mark.parametrize("key, expected", [
    pytest.param("repo zone/tests test-group=integration", "zone/tests", id="repo-zone-integration"),
    pytest.param("repo zone/tests test-group=unit only=a.py,b.py", "zone/tests", id="repo-zone-unit"),
    pytest.param("repo crates/c test-group=integration", "rust", id="repo-crate-integration"),
    pytest.param("repo v2/ test-group=unit", "v2", id="repo-v2-unit"),
])
def test_repo_job_port(tmp_path, key, expected):
    for folder, manifest in TREE.items():
        make(tmp_path, folder, manifest)
    assert job_port({"key": key, "worktree": str(tmp_path)}) == expected


# Each row: the folder "new" before (None: missing; "": a plain folder; else the manifest in it), the port then,
# the manifest written after, and the port asked again: a missing or plain folder is not cached, so a manifest written later changes its port.
CHANGE_ROWS = {
    "missing-folder-then-rust-crate": (None, "swift", "Cargo.toml", "rust"),
    "missing-folder-then-plain-folder": (None, "swift", "", "new"),
    "plain-folder-then-swift-package": ("", "new", "Package.swift", "swift"),
}


@pytest.mark.parametrize("before, first, after, second", CHANGE_ROWS.values(), ids=CHANGE_ROWS)
def test_job_port_after_the_folder_changes(tmp_path, before, first, after, second):
    if before is not None:
        make(tmp_path, "new", before)
    assert port(tmp_path, "new") == first
    make(tmp_path, "new", after)
    assert port(tmp_path, "new") == second
