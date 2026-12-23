# codechi:test zut
import pytest

from dan.layout.place import place
from dan.layout.placement import Placement
from dan.model.layout import Layout


_EXAMPLE = Layout(
    top=("bin", "lib", "docs", "tests", "zone", "share", "Makefile", "README.md", ".gitignore", "layout.toml"),
    roots=(
        Layout.Root("lib/dan/*", {
            "sources": ("*.py", "**/*.py"),
            "tests": ("test_*.py", "**/test_*.py"),
            "docs": ("SPEC.md", "README.md", "CONDITIONS.md"),
        }),
        Layout.Root("tests", {"tests": ("**/*.py", "**/golden/*.json"), "data": ("**/fixtures/**",)}),
        Layout.Root(".", {"docs": ("*.md",), "scripts": ("Makefile",),
                          "output": ("scratchpad/**", "**/__pycache__/**")}),
    ),
)
_NO_FALLBACK = Layout(
    top=("lib",),
    roots=(Layout.Root(".", {"docs": ("**/*.md",)}),
           Layout.Root("lib/dan/*", {"sources": ("*.py",)})),
)
_OUTPUT = Layout(top=("build",), roots=(Layout.Root(".", {"output": ("build/**",)}),))
_NO_ROOT = Layout(top=("x",), roots=(Layout.Root("x/y", {"sources": ("*.py",)}),))
_UNION = Layout(
    top=("lib",),
    roots=(Layout.Root("lib/*", {"sources": ("*.py",)}),
           Layout.Root("lib/a", {"docs": ("*.md",)})),
)
_SOURCE_KINDS = {
    "sources": ("*.py", "**/*.py"),
    "tests": ("test_*.py", "**/test_*.py"),
    "docs": ("SPEC.md", "README.md", "CONDITIONS.md"),
}
_TEST_KINDS = {"tests": ("**/*.py", "**/golden/*.json"), "data": ("**/fixtures/**",)}
_TOP_KINDS = {"docs": ("*.md",), "scripts": ("Makefile",),
              "output": ("scratchpad/**", "**/__pycache__/**")}
_UNION_KINDS = {"sources": ("*.py",), "docs": ("*.md",)}


@pytest.mark.parametrize(
    ("layout", "path", "expected"),
    [
        pytest.param(_EXAMPLE, "lib/dan/layout/place.py",
                     Placement(True, None, "lib/dan/layout", _SOURCE_KINDS, False), id="source"),
        pytest.param(_EXAMPLE, "lib/dan/layout/notes.txt",
                     Placement(False, "root", "lib/dan/layout", _SOURCE_KINDS, False), id="root-refusal"),
        pytest.param(_NO_FALLBACK, "lib/dan/x/notes.md",
                     Placement(False, "root", "lib/dan/x", {"sources": ("*.py",)}, False), id="no-fallback"),
        pytest.param(_EXAMPLE, "notes.txt",
                     Placement(False, "top", None,
                               {"top": ("bin", "lib", "docs", "tests", "zone", "share", "Makefile",
                                        "README.md", ".gitignore", "layout.toml")}, False), id="top-refusal"),
        pytest.param(_EXAMPLE, "Makefile", Placement(True, None, ".", _TOP_KINDS, False), id="makefile"),
        pytest.param(_EXAMPLE, "README.md", Placement(True, None, ".", _TOP_KINDS, False), id="readme"),
        pytest.param(_EXAMPLE, "layout.toml", Placement(True, None, ".", _TOP_KINDS, False), id="top-file-layout-toml"),
        pytest.param(_EXAMPLE, ".gitignore", Placement(True, None, ".", _TOP_KINDS, False), id="top-file-gitignore"),
        pytest.param(_EXAMPLE, "bin/tool", Placement(False, "root", ".", _TOP_KINDS, False), id="top-folder-content"),
        pytest.param(_EXAMPLE, "docs/a.md", Placement(False, "root", ".", _TOP_KINDS, False), id="star-one-folder"),
        pytest.param(_EXAMPLE, "tests/test_x.py", Placement(True, None, "tests", _TEST_KINDS, False), id="globstar-zero"),
        pytest.param(_EXAMPLE, "tests/a/b/golden/x.json",
                     Placement(True, None, "tests", _TEST_KINDS, False), id="golden-nested"),
        pytest.param(_EXAMPLE, "tests/golden/x.json",
                     Placement(True, None, "tests", _TEST_KINDS, False), id="golden-zero-folders"),
        pytest.param(_EXAMPLE, "lib/dan/layout/test_x.py",
                     Placement(True, None, "lib/dan/layout", _SOURCE_KINDS, False), id="source-test"),
        pytest.param(_EXAMPLE, "lib/dan/x.py", Placement(False, "root", ".", _TOP_KINDS, False), id="file-not-root"),
        pytest.param(_EXAMPLE, "lib/dan/layout/sub/x.py",
                     Placement(True, None, "lib/dan/layout", _SOURCE_KINDS, False), id="root-one-level"),
        pytest.param(_EXAMPLE, "lib/dan/layout/__pycache__/x.cpython-311.pyc",
                     Placement(False, "root", "lib/dan/layout", _SOURCE_KINDS, True), id="parent-output"),
        pytest.param(_OUTPUT, "build/a/b.o",
                     Placement(True, None, ".", {"output": ("build/**",)}, True), id="own-output"),
        pytest.param(_NO_ROOT, "x/z.txt", Placement(False, "root", None, {}, False), id="no-root"),
        pytest.param(_UNION, "lib/a/r.md", Placement(True, None, "lib/a", _UNION_KINDS, False), id="union-docs"),
        pytest.param(_UNION, "lib/a/s.py", Placement(True, None, "lib/a", _UNION_KINDS, False), id="union-sources"),
    ],
)
def test_place(layout, path, expected):
    assert place(layout, path) == expected
