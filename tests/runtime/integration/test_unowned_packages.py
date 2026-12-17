# codechi:test zit
import pytest
from dan.fakes.session import CommandFailed
from dan.hooks.zone_guard.code_package_folder import PACKAGE_MARKERS, code_package_folder
from dan.model.process import Result


@pytest.fixture
def repo(tmp_path, runtime_session):
    return tmp_path, runtime_session.ports.proc


@pytest.fixture
def unowned_packages(runtime_session):
    runtime_session.ports.package_rules = (PACKAGE_MARKERS, code_package_folder)
    return lambda repo, ref, lanes: runtime_session.unowned_packages(repo[0], ref, lanes)


def tracked(repo, *files):
    folder, proc = repo
    def ls_tree(request):
        assert request.argv[1:-1] == ("-C", str(folder), "ls-tree", "-r", "-z", "--name-only")
        if request.argv[-1] != "main":
            return 0, Result(128)
        return 0, Result(0, b"".join((f.encode() if isinstance(f, str) else f) + b"\0" for f in files))
    proc.programs["git"] = ls_tree


@pytest.mark.parametrize("marker", ["Cargo.toml", "Package.swift", "pyproject.toml"])
def test_tracked_marker_reports_unowned_folder(unowned_packages, repo, marker):
    tracked(repo, f"crates/cli/{marker}")
    assert unowned_packages(repo, "main", []) == [
        "crates/cli has no lane; its code would fall to the orc zone"
    ]


def test_non_ascii_folder_reports_unowned_package(unowned_packages, repo):
    tracked(repo, "café/Cargo.toml")
    assert unowned_packages(repo, "main", []) == [
        "café has no lane; its code would fall to the orc zone"
    ]


def test_non_utf8_folder_reports_escaped_unowned_package(unowned_packages, repo):
    tracked(repo, b"caf\xe9/Cargo.toml")
    assert unowned_packages(repo, "main", [{"path": "docs"}]) == [
        "caf\\xe9 has no lane; its code would fall to the orc zone"
    ]


def test_folder_with_space_reports_unowned_package(unowned_packages, repo):
    tracked(repo, "my pkg/pyproject.toml")
    assert unowned_packages(repo, "main", []) == [
        "my pkg has no lane; its code would fall to the orc zone"
    ]


def test_root_markers_are_not_packages(unowned_packages, repo):
    tracked(repo, "Cargo.toml", "Package.swift", "pyproject.toml")
    assert unowned_packages(repo, "main", []) == []


@pytest.mark.parametrize("lane", [{"path": "."}, {"path": ".", "owns": ["docs"]}])
def test_root_lane_covers_every_package(unowned_packages, repo, lane):
    tracked(repo, "crates/cli/Cargo.toml", "tools/x/Package.swift")
    assert unowned_packages(repo, "main", [lane]) == []


def test_path_covers_itself_and_descendants_at_segment_boundaries(unowned_packages, repo):
    tracked(repo, "crates/cli/Cargo.toml", "crates/cli/fuzz/Cargo.toml", "crates/clippy/Cargo.toml")
    assert unowned_packages(repo, "main", [{"path": "crates/cli"}]) == [
        "crates/clippy has no lane; its code would fall to the orc zone"
    ]
    assert unowned_packages(repo, "main", [{"path": "crates/c"}]) == [
        "crates/cli has no lane; its code would fall to the orc zone",
        "crates/cli/fuzz has no lane; its code would fall to the orc zone",
        "crates/clippy has no lane; its code would fall to the orc zone",
    ]


def test_lane_glob_covers_matches_and_descendants(unowned_packages, repo):
    tracked(repo, "crates/cli/Cargo.toml", "crates/cli/fuzz/Cargo.toml", "tools/x/Package.swift")
    assert unowned_packages(repo, "main", [{"glob": "crates/*"}]) == [
        "tools/x has no lane; its code would fall to the orc zone"
    ]


@pytest.mark.parametrize("owned", ["crates/cli/fuzz", "crates/cli", "crates/*"])
def test_owns_covers_exact_parent_or_glob(unowned_packages, repo, owned):
    tracked(repo, "crates/cli/fuzz/Cargo.toml", "tools/x/Package.swift")
    assert unowned_packages(repo, "main", [{"path": "docs", "owns": [owned]}]) == [
        "tools/x has no lane; its code would fall to the orc zone"
    ]


def test_pinned_repository_lane_covers_nothing(unowned_packages, repo):
    tracked(repo, "crates/cli/Cargo.toml")
    assert unowned_packages(repo, "main", [{"path": ".", "repo": "elsewhere"}]) == [
        "crates/cli has no lane; its code would fall to the orc zone"
    ]


def test_multiple_folders_are_sorted_and_deduplicated(unowned_packages, repo):
    tracked(repo, "z/Package.swift", "a/Cargo.toml", "a/pyproject.toml")
    assert unowned_packages(repo, "main", []) == [
        "a has no lane; its code would fall to the orc zone",
        "z has no lane; its code would fall to the orc zone",
    ]


def test_only_markers_tracked_at_ref_count(unowned_packages, repo):
    tracked(repo, "tracked/Cargo.toml")
    assert unowned_packages(repo, "main", []) == [
        "tracked has no lane; its code would fall to the orc zone"
    ]


def test_slashes_around_lane_path_are_ignored(unowned_packages, repo):
    tracked(repo, "crates/cli/Cargo.toml", "crates/cli/fuzz/Cargo.toml")
    assert unowned_packages(repo, "main", [{"path": "/crates/cli/"}]) == []


def test_unknown_ref_raises(unowned_packages, repo):
    tracked(repo, "docs/file")
    with pytest.raises(CommandFailed):
        unowned_packages(repo, "not-a-ref", [])
