#!/opt/homebrew/bin/python3 -u
"""Nested crate discovery through the shared interface, with all original inputs."""
import pytest


@pytest.mark.parametrize("paths,folder,expected", [
    (["kit/Package.swift", "kit/rust/Cargo.toml"], "kit", "kit/rust"),
    (["rust-only/rust/Cargo.toml"], "rust-only", None),
    (["swift-only/Package.swift"], "swift-only", None),
    (["both/Package.swift", "both/rust/Cargo.toml", "both/rust/Package.swift"], "both", None),
], ids=["two-ports", "no-swift", "no-cargo", "nested-swift"])
def test_nested_crate_root(paths, folder, expected, write_files, nested_crate):
    workspace = write_files({path: "\n" for path in paths})
    assert nested_crate(workspace, folder) == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
