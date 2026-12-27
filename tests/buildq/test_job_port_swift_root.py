# codechi:test zut
from pathlib import Path

import pytest

from dan.buildq.job_port import job_port
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles


def _tree(tmp_path, files_type=FakeFiles):
    files = files_type(tmp_path, clock=FakeClock())
    for directory, manifest in [("wt/kits/A", "Package.swift"), ("wt/kits/B", "Package.swift"),
                                ("wt/crates/c", "Cargo.toml"), ("outer", "Package.swift")]:
        files.ensure_folder(tmp_path / directory)
        files.write_text(tmp_path / directory / manifest, "")
    files.ensure_folder(tmp_path / "wt/kits/A/Sources")
    files.ensure_folder(tmp_path / "wt/v2")
    return files


def _job(tmp_path, key, mode="package"):
    job = {"key": key.replace("OUTER", str(tmp_path / "outer")), "worktree": str(tmp_path / "wt")}
    if mode == "empty":
        job["env"] = {}
    elif mode is not None:
        job["env"] = {"CODETEAM_SWIFT_BUILD_ROOT": mode}
    return job


@pytest.mark.parametrize("key,mode,worktree,expected", [
    pytest.param("one kits/A owns=", "package", True, "swift kits/A", id="package-a"),
    pytest.param("one kits/B owns=", "package", True, "swift kits/B", id="package-b"),
    pytest.param("one kits/A/Sources owns=", "package", True, "swift kits/A", id="package-child"),
    pytest.param("repo kits/B test-group=unit", "package", True, "swift kits/B", id="repo-package-b"),
    pytest.param("one kits/A owns=", "shared", True, "swift", id="shared-swift"),
    pytest.param("one kits/A owns=", None, True, "swift", id="no-env-swift"),
    pytest.param("one kits/A owns=", "empty", True, "swift", id="empty-env-swift"),
    pytest.param("one gone owns=", "package", True, "swift", id="missing-dir"),
    pytest.param("one v2 owns=", "package", True, "v2", id="plain-folder"),
    pytest.param("one crates/c owns=", "package", True, "rust", id="keyed-rust"),
    pytest.param("one crates/c owns=", None, True, "rust", id="unkeyed-rust"),
    pytest.param("one ../outer owns=", "package", True, "swift", id="relative-outside"),
    pytest.param("one OUTER owns=", "package", True, "swift", id="absolute-outside"),
    pytest.param("one kits/A owns=", "package", False, "swift", id="missing-worktree"),
])
def test_job_port_swift_root(tmp_path, key, mode, worktree, expected):
    job = _job(tmp_path, key, mode)
    if not worktree:
        del job["worktree"]
    assert job_port(job, files=_tree(tmp_path), cache={}) == expected


def test_job_port_swift_root_unreadable(tmp_path):
    class UnreadableFiles(FakeFiles):
        def exists(self, path):
            if Path(path).is_relative_to(tmp_path / "wt/kits/A"):
                raise PermissionError(str(path))
            return super().exists(path)

    files = _tree(tmp_path, UnreadableFiles)
    assert job_port(_job(tmp_path, "one kits/A owns="), files=files, cache={}) == "swift"


def test_job_port_swift_root_shared_cache(tmp_path):
    files = _tree(tmp_path)
    cache = {}
    keyed = _job(tmp_path, "one kits/A owns=")
    unkeyed = _job(tmp_path, "one kits/A owns=", None)
    assert job_port(keyed, files=files, cache=cache) == "swift kits/A"
    assert job_port(unkeyed, files=files, cache=cache) == "swift"
    assert job_port(keyed, files=files, cache=cache) == "swift kits/A"
