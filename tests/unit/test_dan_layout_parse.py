# codechi:test zut
import re

import pytest

from dan.layout.layout_error import LayoutError
from dan.layout.parse_layout import parse_layout
from dan.model.layout import Layout


@pytest.mark.parametrize(
    ("text", "expected", "key"),
    [
        pytest.param(
            '''top = ["bin", "lib", "docs", "tests", "zone", "share", "Makefile", "README.md", ".gitignore", "layout.toml"]

[[root]]
path = "lib/dan/*"
sources = ["*.py", "**/*.py"]
tests = ["test_*.py", "**/test_*.py"]
docs = ["SPEC.md", "README.md", "CONDITIONS.md"]

[[root]]
path = "tests"
tests = ["**/*.py", "**/golden/*.json"]
data = ["**/fixtures/**"]

[[root]]
path = "."
docs = ["*.md"]
scripts = ["Makefile"]
output = ["scratchpad/**", "**/__pycache__/**"]
''',
            Layout(
                ("bin", "lib", "docs", "tests", "zone", "share", "Makefile", "README.md", ".gitignore", "layout.toml"),
                (
                    Layout.Root("lib/dan/*", {
                        "sources": ("*.py", "**/*.py"),
                        "tests": ("test_*.py", "**/test_*.py"),
                        "docs": ("SPEC.md", "README.md", "CONDITIONS.md"),
                    }),
                    Layout.Root("tests", {
                        "tests": ("**/*.py", "**/golden/*.json"),
                        "data": ("**/fixtures/**",),
                    }),
                    Layout.Root(".", {
                        "docs": ("*.md",),
                        "scripts": ("Makefile",),
                        "output": ("scratchpad/**", "**/__pycache__/**"),
                    }),
                ),
            ),
            None,
            id="example",
        ),
        pytest.param('top = [', None, "Invalid", id="bad-toml"),
        pytest.param('top = "bin"', None, "top", id="top-string"),
        pytest.param('top = [1]', None, "top", id="top-element"),
        pytest.param('top = []\n[[root]]\nsources = ["*.py"]', None, "path", id="path-missing"),
        pytest.param('top = []\n[[root]]\npath = 3', None, "path", id="path-integer"),
        pytest.param('top = []\n[[root]]\npath = "."\nsources = "*.py"', None, "sources", id="sources-string"),
        pytest.param('top = []\n[[root]]\npath = "."\ntests = [1]', None, "tests", id="tests-element"),
        pytest.param('top = []\n[root]\npath = "."', None, "root", id="root-table"),
    ],
)
def test_parse_layout(text, expected, key):
    if expected is not None:
        assert parse_layout(text) == expected
    else:
        with pytest.raises(LayoutError) as error:
            parse_layout(text)
        assert isinstance(error.value, ValueError)
        if key is not None:
            assert re.search(rf"\b{re.escape(key)}\b", str(error.value))
