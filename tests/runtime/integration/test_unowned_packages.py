import importlib.util
import os
from pathlib import Path
import subprocess

import pytest


ROOT = Path(__file__).resolve().parents[3]


@pytest.fixture
def unowned_packages():
    spec = importlib.util.spec_from_file_location(
        "unowned_packages_under_test", ROOT / "bin/land_v55/session/unowned_packages.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.unowned_packages


@pytest.fixture
def repo(tmp_path, monkeypatch):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    subprocess.run(["git", "init", "-q", "-b", "main", str(tmp_path)], check=True)
    return tmp_path


def commit(repo, *files):
    for name in files:
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture\n")
    subprocess.run(["git", "-C", str(repo), "add", "--", *files], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)


@pytest.mark.parametrize("marker", ["Cargo.toml", "Package.swift", "pyproject.toml"])
def test_tracked_marker_reports_unowned_folder(unowned_packages, repo, marker):
    commit(repo, f"crates/cli/{marker}")
    assert unowned_packages(repo, "main", []) == [
        "crates/cli has no lane; its code would fall to the orc zone"
    ]


def test_non_ascii_folder_reports_unowned_package(unowned_packages, repo):
    commit(repo, "café/Cargo.toml")
    assert unowned_packages(repo, "main", []) == [
        "café has no lane; its code would fall to the orc zone"
    ]


def test_non_utf8_folder_reports_escaped_unowned_package(unowned_packages, repo):
    blob = subprocess.run(
        ["git", "-C", str(repo), "hash-object", "-w", "--stdin"],
        input=b"fixture\n", capture_output=True, check=True,
    ).stdout.strip()
    subprocess.run(
        [b"git", b"-C", os.fsencode(repo), b"update-index", b"--add", b"--cacheinfo",
         b"100644," + blob + b",caf\xe9/Cargo.toml"],
        check=True,
    )
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=Test", "-c",
                    "user.email=test@example.invalid", "commit", "-qm", "fixture"], check=True)
    assert unowned_packages(repo, "main", [{"path": "docs"}]) == [
        "caf\\xe9 has no lane; its code would fall to the orc zone"
    ]


def test_folder_with_space_reports_unowned_package(unowned_packages, repo):
    commit(repo, "my pkg/pyproject.toml")
    assert unowned_packages(repo, "main", []) == [
        "my pkg has no lane; its code would fall to the orc zone"
    ]


def test_root_markers_are_not_packages(unowned_packages, repo):
    commit(repo, "Cargo.toml", "Package.swift", "pyproject.toml")
    assert unowned_packages(repo, "main", []) == []


@pytest.mark.parametrize("lane", [{"path": "."}, {"path": ".", "owns": ["docs"]}])
def test_root_lane_covers_every_package(unowned_packages, repo, lane):
    commit(repo, "crates/cli/Cargo.toml", "tools/x/Package.swift")
    assert unowned_packages(repo, "main", [lane]) == []


def test_path_covers_itself_and_descendants_at_segment_boundaries(unowned_packages, repo):
    commit(repo, "crates/cli/Cargo.toml", "crates/cli/fuzz/Cargo.toml", "crates/clippy/Cargo.toml")
    assert unowned_packages(repo, "main", [{"path": "crates/cli"}]) == [
        "crates/clippy has no lane; its code would fall to the orc zone"
    ]
    assert unowned_packages(repo, "main", [{"path": "crates/c"}]) == [
        "crates/cli has no lane; its code would fall to the orc zone",
        "crates/cli/fuzz has no lane; its code would fall to the orc zone",
        "crates/clippy has no lane; its code would fall to the orc zone",
    ]


def test_lane_glob_covers_matches_and_descendants(unowned_packages, repo):
    commit(repo, "crates/cli/Cargo.toml", "crates/cli/fuzz/Cargo.toml", "tools/x/Package.swift")
    assert unowned_packages(repo, "main", [{"glob": "crates/*"}]) == [
        "tools/x has no lane; its code would fall to the orc zone"
    ]


@pytest.mark.parametrize("owned", ["crates/cli/fuzz", "crates/cli", "crates/*"])
def test_owns_covers_exact_parent_or_glob(unowned_packages, repo, owned):
    commit(repo, "crates/cli/fuzz/Cargo.toml", "tools/x/Package.swift")
    assert unowned_packages(repo, "main", [{"path": "docs", "owns": [owned]}]) == [
        "tools/x has no lane; its code would fall to the orc zone"
    ]


def test_pinned_repository_lane_covers_nothing(unowned_packages, repo):
    commit(repo, "crates/cli/Cargo.toml")
    assert unowned_packages(repo, "main", [{"path": ".", "repo": "elsewhere"}]) == [
        "crates/cli has no lane; its code would fall to the orc zone"
    ]


def test_multiple_folders_are_sorted_and_deduplicated(unowned_packages, repo):
    commit(repo, "z/Package.swift", "a/Cargo.toml", "a/pyproject.toml")
    assert unowned_packages(repo, "main", []) == [
        "a has no lane; its code would fall to the orc zone",
        "z has no lane; its code would fall to the orc zone",
    ]


def test_only_markers_tracked_at_ref_count(unowned_packages, repo):
    commit(repo, "tracked/Cargo.toml")
    subprocess.run(["git", "-C", str(repo), "checkout", "-qb", "other"], check=True)
    commit(repo, "other/Package.swift")
    (repo / "untracked").mkdir()
    (repo / "untracked/pyproject.toml").write_text("fixture\n")
    assert unowned_packages(repo, "main", []) == [
        "tracked has no lane; its code would fall to the orc zone"
    ]


def test_slashes_around_lane_path_are_ignored(unowned_packages, repo):
    commit(repo, "crates/cli/Cargo.toml", "crates/cli/fuzz/Cargo.toml")
    assert unowned_packages(repo, "main", [{"path": "/crates/cli/"}]) == []


def test_unknown_ref_raises(unowned_packages, repo):
    commit(repo, "docs/file")
    with pytest.raises(subprocess.CalledProcessError):
        unowned_packages(repo, "not-a-ref", [])
