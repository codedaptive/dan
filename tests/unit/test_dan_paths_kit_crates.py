# codechi:test zut
import pytest

from dan.paths.kit_crates import kit_crates


@pytest.mark.parametrize("kit,tracked,expected", [
    pytest.param("KIT", (p for p in ["KIT/rust/Cargo.toml", "KIT/rust/schema-migrations/Cargo.toml",
                                    "KIT/rust/src/lib.rs"]),
                 ["KIT/rust", "KIT/rust/schema-migrations"], id="nested-generator"),
    pytest.param("KIT", ["KIT/a.py", "KIT/sub/b.rs"], [], id="no-crates"),
    pytest.param("KIT", ["OTHER/Cargo.toml", "KITX/rust/Cargo.toml", "Cargo.toml", "KIT/core/Cargo.toml"],
                 ["KIT/core"], id="outside-kit"),
    pytest.param("KIT", ["KIT/Cargo.toml", "KIT/swift/Package.swift", "KIT/rust/Cargo.toml"],
                 ["KIT/rust", "KIT/swift"], id="swift-rust-exclude-kit"),
    pytest.param("KIT", ["KIT/x/Cargo.toml", "KIT/x/Package.swift"], ["KIT/x"], id="both-markers"),
    pytest.param("KIT", ["KIT/a-b/Cargo.toml", "KIT/a/Cargo.toml", "KIT/a/c/Cargo.toml"],
                 ["KIT/a", "KIT/a/c", "KIT/a-b"], id="component-order"),
    pytest.param("", ["Cargo.toml", "rust/Cargo.toml", "swift/Package.swift"],
                 ["rust", "swift"], id="root-empty"),
    pytest.param(".", ["Cargo.toml", "rust/Cargo.toml", "swift/Package.swift"],
                 ["rust", "swift"], id="root-dot"),
    pytest.param("KIT", ["KIT/x/NotCargo.toml"], [], id="manifest-suffix"),
    pytest.param("kit", ["kit/Package.swift", "kit/Tests/Fixtures/Package.swift"],
                 [], id="deep-fixture-swift"),
    pytest.param("kit", ["kit/Package.swift", "kit/vendor/x/Cargo.toml"],
                 [], id="deep-vendor-cargo"),
    pytest.param("KIT", ["KIT/vendor/a/b/Cargo.toml", "KIT/Tests/Fixtures/p/Package.swift",
                         "KIT/Tests/Package.swift", "KIT/rust/Cargo.toml"],
                 ["KIT/Tests", "KIT/rust"], id="excluded-descendants"),
    pytest.param("vendor/kit", ["vendor/kit/core/Cargo.toml"],
                 ["vendor/kit/core"], id="kit-under-vendor"),
    pytest.param("KIT", ["KIT/python/pyproject.toml", "KIT/python/sub/pyproject.toml",
                         "KIT/python/sub/x.py"],
                 ["KIT/python", "KIT/python/sub"], id="nested-pyproject"),
    pytest.param("KIT", ["KIT/vendor/p/pyproject.toml", "KIT/Tests/Fixtures/q/pyproject.toml",
                         "KIT/py/pyproject.toml"],
                 ["KIT/py"], id="pyproject-excluded"),
    pytest.param("KIT", ["KIT/a-b/Cargo.toml", "KIT/a/c/pyproject.toml", "KIT/a/Cargo.toml",
                         "KIT/b/pyproject.toml"],
                 ["KIT/a", "KIT/a/c", "KIT/a-b", "KIT/b"], id="pyproject-among-cargo"),
    pytest.param("KIT", ["KIT/x/Cargo.toml", "KIT/x/pyproject.toml"],
                 ["KIT/x"], id="cargo-and-pyproject"),
    pytest.param("KIT", ["KIT/Fixtures/Cargo.toml", "KIT/rust/Cargo.toml"],
                 ["KIT/rust"], id="lone-fixtures-manifest"),
    pytest.param("KIT", ["KIT/a/Cargo.toml", "KIT/a/b/c/fixtures/d/pyproject.toml"],
                 ["KIT/a"], id="fixtures-at-depth"),
    pytest.param("KIT", ["KIT/Fixtures/data.json", "KIT/Fixtures/p/Cargo.toml"],
                 [], id="fixtures-no-manifest"),
    pytest.param("KIT", ["KIT/fixtures_helpers/Cargo.toml"],
                 ["KIT/fixtures_helpers"], id="fixtures-helpers-kept"),
])
def test_kit_crates(kit, tracked, expected):
    assert kit_crates(kit, tracked) == expected
