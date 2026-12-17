# codechi:test zit
"""D587: identify code package folders below a repository root."""
from dan.testing.hooks import hook_inputs

import pytest

from dan.hooks.zone_guard.code_package_folder import PACKAGE_MARKERS, code_package_folder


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
    files = hook_inputs()["ports"].files
    files.ensure_folder(repo)
    for marker in markers:
        marker_path = tmp_path / marker
        files.ensure_folder(marker_path.parent)
        files.write(marker_path, "")
    path = tmp_path / path
    if path.name == "main.rs":
        files.ensure_folder(path.parent)
    if as_string:
        path, repo = str(path), str(repo)
    assert code_package_folder(files, path, repo) == (tmp_path / expected if expected else None)


def test_resolves_symlinks_before_containment(tmp_path):
    repo = tmp_path / "repo"
    pkg = repo / "pkg"
    files = hook_inputs()["ports"].files
    files.ensure_folder(pkg)
    files.write(pkg / "pyproject.toml", "")
    alias = tmp_path / "alias"
    files.links[alias] = str(pkg)
    assert code_package_folder(files, alias / "new.py", repo) == pkg
