"""is_module_name: whether a validation test's name is a dotted Python module name (Orc ruling #6998)."""
import importlib
import sys

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_is_module_name")


# Every file extension the rule knows, written out here (not read from the module) so a dropped entry fails.
FILE_EXTENSIONS = [
    "py", "pyi", "ts", "tsx", "js", "jsx", "mjs", "cjs", "swift", "rs", "sh", "bash", "zsh",
    "go", "rb", "java", "kt", "kts", "c", "h", "cc", "cpp", "hpp", "m", "mm", "cs", "php",
    "json", "toml", "yaml", "yml", "md", "txt",
]


@pytest.mark.parametrize("name, expected", [
    *[pytest.param(name, True, id=f"module-{name}") for name in ("pkg.mod.test_x", "tests.unit.test_x", "test_x", "a.b")],
    *[pytest.param(f"check.test.{ext}", False, id=f"extension-{ext}") for ext in FILE_EXTENSIONS],
    *[pytest.param(name, False, id=f"invalid-{name}") for name in (
        "lib/foo.py", "tests/unit/test_x", "a-b.test_x", "1pkg.test_x", "pkg..test_x", "")],
])
def test_is_module_name(name, expected):
    assert cl.is_module_name(name) is expected


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
