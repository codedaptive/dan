"""is_module_name: whether a validation test's name is a dotted Python module name (Orc ruling #6998)."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

loader = importlib.machinery.SourceFileLoader(
    "cl_is_module_name", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land")
)
cl = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize("name", ["pkg.mod.test_x", "tests.unit.test_x", "test_x", "a.b"])
def test_identifier_parts_ending_in_no_extension_are_a_module(name):
    assert cl.is_module_name(name) is True


# Every file extension the rule knows, written out here (not read from the module) so a dropped entry fails.
FILE_EXTENSIONS = [
    "py", "pyi", "ts", "tsx", "js", "jsx", "mjs", "cjs", "swift", "rs", "sh", "bash", "zsh",
    "go", "rb", "java", "kt", "kts", "c", "h", "cc", "cpp", "hpp", "m", "mm", "cs", "php",
    "json", "toml", "yaml", "yml", "md", "txt",
]


@pytest.mark.parametrize("ext", FILE_EXTENSIONS)
def test_a_name_ending_in_a_file_extension_is_not_a_module(ext):
    assert cl.is_module_name(f"check.test.{ext}") is False


@pytest.mark.parametrize("name", [
    "lib/foo.py", "tests/unit/test_x", "a-b.test_x", "1pkg.test_x", "pkg..test_x", "",
])
def test_paths_and_non_identifier_names_are_not_a_module(name):
    assert cl.is_module_name(name) is False


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))
