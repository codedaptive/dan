# codechi:test rit
"""is_module_name: whether a validation test's name is a dotted Python module name (Orc ruling #6998)."""

import dan.landing.owners.tests_map as subject
import pytest

# Every file extension the rule knows, written out here (not read from the module) so a dropped entry fails.
FILE_EXTENSIONS = [
    "py",
    "pyi",
    "ts",
    "tsx",
    "js",
    "jsx",
    "mjs",
    "cjs",
    "swift",
    "rs",
    "sh",
    "bash",
    "zsh",
    "go",
    "rb",
    "java",
    "kt",
    "kts",
    "c",
    "h",
    "cc",
    "cpp",
    "hpp",
    "m",
    "mm",
    "cs",
    "php",
    "json",
    "toml",
    "yaml",
    "yml",
    "md",
    "txt",
]


@pytest.mark.parametrize(
    "name, expected",
    [
        *[
            pytest.param(name, True, id=f"module-{name}")
            for name in ("pkg.mod.test_x", "tests.unit.test_x", "test_x", "a.b")
        ],
        *[pytest.param(f"check.test.{ext}", False, id=f"extension-{ext}") for ext in FILE_EXTENSIONS],
        *[
            pytest.param(name, False, id=f"invalid-{name}")
            for name in ("lib/foo.py", "tests/unit/test_x", "a-b.test_x", "1pkg.test_x", "pkg..test_x", "")
        ],
    ],
)
def test_is_module_name(name, expected):
    assert subject.is_module_name(name) is expected
