"""D587: identify code package folders below a repository root."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share" / "claude-hooks"))
from code_package_folder import PACKAGE_MARKERS, code_package_folder


def test_package_markers():
    assert PACKAGE_MARKERS == ("Cargo.toml", "Package.swift", "pyproject.toml")


@pytest.mark.parametrize("markers, path, expected, as_string", [
    pytest.param(["repo/crates/cli/Cargo.toml"], "repo/crates/cli/src/main.rs", "repo/crates/cli", False, id="file_inside_cargo_package"),
    pytest.param(["repo/crates/cli/Cargo.toml", "repo/crates/cli/fuzz/Cargo.toml"], "repo/crates/cli/fuzz/src/main.rs", "repo/crates/cli/fuzz", False, id="nearest_nested_package"),
    pytest.param(["repo/pkg/Package.swift"], "repo/pkg/new.file", "repo/pkg", True, id="swift_marker"),
    pytest.param(["repo/pkg/pyproject.toml"], "repo/pkg/new.file", "repo/pkg", True, id="python_marker"),
    pytest.param(["repo/Cargo.toml"], "repo/src/x.rs", None, False, id="root_marker_does_not_make_root_a_package"),
    pytest.param(["repo/Cargo.toml"], "repo/Cargo.toml", None, False, id="root_marker_path_is_not_a_package"),
    pytest.param([], "repo/crates/new/Cargo.toml", "repo/crates/new", False, id="new_marker_names_its_parent"),
    pytest.param(["repo/pkg/Cargo.toml"], "repo/pkg", "repo/pkg", False, id="package_directory_itself"),
    pytest.param(["repo/pkg/Cargo.toml"], "repo/pkg/new/deep/file.rs", "repo/pkg", False, id="nonexistent_file_inside_existing_package"),
    pytest.param(["outside/Cargo.toml"], "outside/x.rs", None, False, id="outside_repository"),
    pytest.param(["repo/pkg/Cargo.lock"], "repo/pkg/x", None, False, id="cargo_lock_is_not_a_marker"),
    pytest.param(["repo/pkg/package.json"], "repo/pkg/x", None, False, id="package_json_is_not_a_marker"),
])
def test_code_package_folder(tmp_path, markers, path, expected, as_string):
    repo = tmp_path / "repo"
    repo.mkdir()
    for marker in markers:
        marker_path = tmp_path / marker
        marker_path.parent.mkdir(parents=True, exist_ok=True)
        marker_path.touch()
    path = tmp_path / path
    if path.name == "main.rs":
        path.parent.mkdir(parents=True, exist_ok=True)
    if as_string:
        path, repo = str(path), str(repo)
    assert code_package_folder(path, repo) == (tmp_path / expected if expected else None)


def test_resolves_symlinks_before_containment(tmp_path):
    repo = tmp_path / "repo"
    pkg = repo / "pkg"
    pkg.mkdir(parents=True)
    (pkg / "pyproject.toml").touch()
    alias = tmp_path / "alias"
    alias.symlink_to(pkg, target_is_directory=True)
    assert code_package_folder(alias / "new.py", repo) == pkg.resolve()
