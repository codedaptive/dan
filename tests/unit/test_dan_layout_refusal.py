# codechi:test zut
import pytest

from dan.layout.place import place
from dan.layout.refusal import refusal
from dan.layout.refused import refused
from dan.model.layout import Layout


_LAYOUT = Layout(
    top=("lib", "docs"),
    roots=(
        Layout.Root("lib/dan/*", {"sources": ("*.py", "**/*.py"), "docs": ("SPEC.md",)}),
    ),
)
_NO_ROOT = Layout(
    top=("x",),
    roots=(
        Layout.Root("x/y", {"sources": ("*.py",)}),
        Layout.Root("x/w", {"docs": ("*.md",)}),
    ),
)
_OUTPUT = Layout(top=("build",), roots=(Layout.Root(".", {"output": ("build/**",)}),))


@pytest.mark.parametrize(
    ("layout", "path", "expected"),
    [
        pytest.param(_LAYOUT, "lib/dan/x/source.py", False, id="inside"),
        pytest.param(_LAYOUT, "other/file.py", True, id="outside-top"),
        pytest.param(_LAYOUT, "lib/dan/x/notes.txt", True, id="outside-root"),
        pytest.param(_OUTPUT, "build/a.o", True, id="output"),
    ],
)
def test_refused(layout, path, expected):
    assert refused(place(layout, path)) is expected


@pytest.mark.parametrize(
    ("layout", "path", "expected"),
    [
        pytest.param(
            _LAYOUT,
            "lib/dan/x/notes.txt",
            "lib/dan/x/notes.txt is outside the layout (rule root); "
            "lib/dan/x allows sources: *.py, **/*.py; docs: SPEC.md",
            id="outside-root",
        ),
        pytest.param(
            _LAYOUT,
            "other/file.py",
            "other/file.py is outside the layout (rule top); top-level entries allowed: lib, docs",
            id="top",
        ),
        pytest.param(
            _NO_ROOT,
            "x/z.txt",
            "x/z.txt is outside the layout (rule root); no root covers x; roots: x/y, x/w",
            id="no-root",
        ),
        pytest.param(
            _OUTPUT,
            "build/a.o",
            "build/a.o is under an output glob; output is never committed",
            id="output",
        ),
    ],
)
def test_refusal(layout, path, expected):
    assert refusal(layout, path, place(layout, path)) == expected
