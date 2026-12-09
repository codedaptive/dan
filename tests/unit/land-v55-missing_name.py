"""Names carried by missing-item compile and import errors."""
import importlib
import sys

import pytest


cl = importlib.import_module("land-v55-setup").load_entry("cl_missing_name")


@pytest.mark.parametrize("failure, expected", [
    ("crates/cli/src/check/settle_rule.rs:46 error[E0425]: cannot find function `run_clippy_with_config_files_as` in crate `engines`", "run_clippy_with_config_files_as"),
    ("error[E0425]: cannot find function run_clippy_with_config_files_as in crate engines", "run_clippy_with_config_files_as"),
    ("error[E0433]: failed to resolve: use of undeclared type `Engine`", "Engine"),
    ("src/lib.rs:7 error[E0412]: cannot find type `Engine` in this scope", "Engine"),
    ("error[E0599]: no method named `drive` found for struct `Engine`", "drive"),
    ("error[E0599]: no function or associated item named `new` found for struct `Engine`", "new"),
    ("error[E0599]: no variant or associated item named `Bogus` found for enum `Mode` in the current scope", "Bogus"),
    ("error[E0599]: no associated item named `MAX` found for type `u8`", "MAX"),
    ("app/main.py:2 ImportError: cannot import name 'Engine' from 'engines'", "Engine"),
    ("ImportError: cannot import name Engine from engines", "Engine"),
    ("app/main.py:4 AttributeError: module 'engines' has no attribute 'drive'", "drive"),
    ("AttributeError: module engines has no attribute drive", "drive"),
    ("tests/test_app.py:8 AssertionError: expected Engine", None),
    ("src/lib.rs:3 error[E0308]: mismatched types", None),
    ("tests/test_app.py:8 test failed", None),
], ids=["rust-function-quoted", "rust-function-bare", "rust-resolution", "rust-type", "rust-method",
        "rust-associated", "rust-variant-associated", "rust-associated-item", "python-import-quoted",
        "python-import-bare", "python-attribute-quoted", "python-attribute-bare", "assertion", "rust-types",
        "test-failure"])
def test_missing_name(failure, expected):
    assert cl.missing_name(failure) == expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
