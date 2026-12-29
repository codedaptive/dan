import pytest

from dan.landing.folders.ting_reason_unreadable import ting_reason_unreadable


@pytest.mark.parametrize("kind,detail,files,tracked,token", [
    pytest.param("not-indexed", "2 files not in the index: a.py, b.py", {"a.py"}, [], "a.py", id="not-indexed-call-file"),
    pytest.param("not-indexed", "2 files not in the index: a.py, b.py", {"c.py"}, [], None, id="not-indexed-other-files"),
    pytest.param("not-indexed", "4 files not in the index", {"a.py"}, [], "index", id="not-indexed-count"),
    pytest.param("not-indexed", "0 files not in the index", {"a.py"}, [], None, id="not-indexed-zero"),
    pytest.param("unresolved", "3 unresolved references named pathlib, os.path, JjError", {"a.py"}, ["app/pkg/mod.py"], None, id="unresolved-external"),
    pytest.param("unresolved", "1 unresolved references named pkg.mod", {"a.py"}, ["app/pkg/mod.py"], "pkg.mod", id="unresolved-module"),
    pytest.param("unresolved", "1 unresolved references named app/pkg/mod.py", {"a.py"}, ["app/pkg/mod.py"], "app/pkg/mod.py", id="unresolved-path"),
    pytest.param("unresolved", "1 unresolved references named mod.py", {"a.py"}, ["app/pkg/mod.py"], "mod.py", id="unresolved-basename"),
    pytest.param("unresolved", "1 unresolved references named mod", {"a.py"}, ["app/pkg/mod.py"], "mod", id="unresolved-bare-module"),
    pytest.param("unresolved", "5 unresolved references named pathlib, os, +3 more", {"a.py"}, ["app/pkg/mod.py"], "+3 more", id="unresolved-cut"),
    pytest.param("cut-short", "cut short by depth 5", {"a.py"}, [], "cut short by depth 5", id="cut-short-depth"),
])
def test_ting_reason_unreadable(kind, detail, files, tracked, token):
    result = ting_reason_unreadable({"kind": kind, "detail": detail}, files, lambda: tracked)
    if token is None:
        assert result is None
    else:
        assert result is not None and token in result
