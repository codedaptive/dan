# codechi:test zut
import pytest

from dan.layout.has_place import has_place
from dan.model.layout import Layout


@pytest.mark.parametrize(
    ("layout", "entry", "expected"),
    [
        pytest.param(Layout(("lib",), (Layout.Root("lib/dan/*", {}),)),
                     "lib/dan/layout", True, id="folder-under-root"),
        pytest.param(Layout(("lib",), (Layout.Root("lib/dan/*", {}),)),
                     "lib/dan/layout/**", True, id="glob-under-root"),
        pytest.param(Layout(("tests",), (Layout.Root("tests", {}),)),
                     "tests/unit/fixtures", True, id="parent-matched-by-root-glob"),
        pytest.param(Layout(("lib",), (Layout.Root(".", {}),)),
                     "v2/codeteam2", False, id="first-part-not-in-top"),
        pytest.param(Layout(("lib",), (Layout.Root("tests", {}),)),
                     "lib/dan", False, id="no-root-matching"),
        pytest.param(Layout(("zone",), (Layout.Root(".", {}),)),
                     "zone/docs", True, id="dot-root"),
        pytest.param(Layout(("Makefile",), (Layout.Root("lib/dan/*", {}),)),
                     "Makefile", True, id="bare-top-level-file"),
        pytest.param(Layout(("docs",), (Layout.Root("lib/dan/*", {}),)),
                     "docs", True, id="bare-top-folder"),
        pytest.param(Layout(("lib",), (Layout.Root("lib/dan/*", {}),)),
                     "lib/dan/layout/place.py", True, id="file-under-root"),
        pytest.param(Layout(("zone",), (Layout.Root("lib/dan/*", {}),)),
                     "zone/Makefile", False, id="file-in-top-under-no-root"),
        pytest.param(Layout(("lib",), (Layout.Root("tests", {}),
                                      Layout.Root("lib/dan", {"docs": ("*.md",)}))),
                     "lib/dan/source.py", True, id="later-root-kinds-irrelevant"),
    ],
)
def test_has_place(layout, entry, expected):
    assert has_place(layout, entry) is expected
